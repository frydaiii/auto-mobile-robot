// Opt-in simulator actuator receiver and local sensor capture boundary.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <map>
#include <mutex>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>

#include <cerrno>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

#include <gz/math/DiffDriveOdometry.hh>
#include <gz/msgs/imu.pb.h>
#include <gz/msgs/laserscan.pb.h>
#include <gz/msgs/odometry.pb.h>
#include <gz/msgs/pose_v.pb.h>
#include <gz/plugin/Register.hh>
#include <gz/sim/Conversions.hh>
#include <gz/sim/EntityComponentManager.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/System.hh>
#include <gz/sim/components/JointPosition.hh>
#include <gz/sim/components/JointVelocity.hh>
#include <gz/sim/components/JointVelocityCmd.hh>
#include <gz/transport/Node.hh>

namespace amr_simulation
{
namespace
{
using Clock = std::chrono::steady_clock;
using Integer = std::int64_t;
constexpr Integer leaseLimit = 60'000'000;
constexpr Integer connectionTimeout = 200'000'000;

Integer Nanoseconds(Clock::duration value)
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(value).count();
}

Integer Now()
{
  return Nanoseconds(Clock::now().time_since_epoch());
}

std::string SocketPath(const std::shared_ptr<const sdf::Element> &config)
{
  const auto path = config->Get<std::string>("socket", "").first;
  const auto slash = path.find_last_of('/');
  struct stat info{};
  if (path.empty() || path.front() != '/' || path.size() >= sizeof(sockaddr_un::sun_path) ||
      slash == std::string::npos ||
      lstat(path.substr(0, slash).c_str(), &info) != 0 ||
      !S_ISDIR(info.st_mode) || info.st_uid != getuid() || (info.st_mode & 077))
    throw std::invalid_argument("Mode profile actuator socket requires an owner-only directory");
  return path;
}
}  // namespace

class ModeProfile final : public gz::sim::System,
                          public gz::sim::ISystemConfigure,
                          public gz::sim::ISystemPreUpdate,
                          public gz::sim::ISystemPostUpdate
{
public:
  ~ModeProfile() override
  {
    transport.Unsubscribe("/scan");
    transport.Unsubscribe("/sim/imu");
    Disconnect();
    if (server >= 0)
      close(server);
    if (socketBound)
      unlink(socketPath.c_str());
  }

  void Configure(const gz::sim::Entity &entity, const std::shared_ptr<const sdf::Element> &sdf,
                 gz::sim::EntityComponentManager &, gz::sim::EventManager &) override
  {
    model = gz::sim::Model(entity);
    wheelRadius = sdf->Get<double>("wheel_radius", 0.0325).first;
    wheelSeparation = sdf->Get<double>("wheel_separation", 0.22).first;
    maxWheel = sdf->Get<double>("max_wheel_rpm", 60.0).first * 0.10471975511965977;
    if (!(std::isfinite(wheelRadius) && wheelRadius > 0 && std::isfinite(wheelSeparation) &&
          wheelSeparation > 0 && std::isfinite(maxWheel) && maxWheel > 0))
      throw std::invalid_argument("Invalid mode profile wheel configuration");
    odometry.SetWheelParams(wheelSeparation, wheelRadius, wheelRadius);
    socketPath = SocketPath(sdf);
    sourceEpoch = std::to_string(Now());
    transport.Subscribe("/scan", &ModeProfile::OnScan, this);
    transport.Subscribe("/sim/imu", &ModeProfile::OnImu, this);
    odomPublisher = transport.Advertise<gz::msgs::Odometry>("/model/amr/odometry");
    tfPublisher = transport.Advertise<gz::msgs::Pose_V>("/model/amr/tf");
  }

  void PreUpdate(const gz::sim::UpdateInfo &info, gz::sim::EntityComponentManager &ecm) override
  {
    const auto now = Now();
    if (info.dt < Clock::duration::zero() || (lastStep && info.simTime < *lastStep))
      ResetCapture();
    if (!info.paused)
      MarkCapture(info.simTime, now);
    lastStep = info.simTime;

    // Rendering initialization can pause the world for longer than a lease.
    // Expose the receiver only when all acquisition sources have started.
    if (server < 0 && CaptureReady())
      OpenServer();
    if (client >= 0 && now >= lastLease + connectionTimeout)
      Disconnect();
    if (client < 0)
      Accept(now);
    ReadClient(now);
    Apply(ecm, Now(), info.paused);
    DeliverSamples();
  }

  void PostUpdate(const gz::sim::UpdateInfo &info,
                  const gz::sim::EntityComponentManager &ecm) override
  {
    if (info.paused || !lastStep || info.simTime < lastFeedback + std::chrono::milliseconds(20))
      return;
    const auto left = ReadWheel(ecm, joints[0]);
    const auto right = ReadWheel(ecm, joints[1]);
    if (!left || !right)
      return;
    lastFeedback = info.simTime;
    std::ostringstream data;
    data << std::setprecision(17) << left->first << ' ' << right->first
         << ' ' << left->second << ' ' << right->second;
    RecordSample(0, "wheel_feedback", "base_link", Nanoseconds(info.simTime), data.str());
    PublishOdometry(info, left->first, right->first);
  }

private:
  bool CaptureReady()
  {
    std::lock_guard lock(captureMutex);
    return std::all_of(samples.begin(), samples.end(),
                       [](const auto &sample) { return !sample.second.empty(); });
  }

  void OpenServer()
  {
    server = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    sockaddr_un address{};
    address.sun_family = AF_UNIX;
    socketPath.copy(address.sun_path, sizeof(address.sun_path) - 1);
    if (server < 0 || bind(server, reinterpret_cast<const sockaddr *>(&address),
                           sizeof(address)) != 0)
      throw std::runtime_error("Could not bind the simulation actuator socket");
    socketBound = true;
    if (listen(server, 4) != 0)
      throw std::runtime_error("Could not listen on the simulation actuator socket");
  }

  void Disconnect()
  {
    if (client >= 0)
      close(client);
    client = -1;
    gateEpoch.clear();
    announcedEpoch.clear();
    leaseExpiry = 0;
    leaseSequence = 0;
  }

  void Accept(Integer now)
  {
    if (server < 0)
      return;
    const int peer = accept4(server, nullptr, nullptr, SOCK_NONBLOCK | SOCK_CLOEXEC);
    if (peer < 0)
      return;
    struct ucred identity{};
    socklen_t length = sizeof(identity);
    if (getsockopt(peer, SOL_SOCKET, SO_PEERCRED, &identity, &length) != 0 ||
        identity.uid != getuid())
    {
      close(peer);
      return;
    }
    client = peer;
    lastLease = now;
  }

  bool Send(const std::string &packet) const
  {
    return client >= 0 && send(client, packet.data(), packet.size(), MSG_NOSIGNAL) >= 0;
  }

  void ReadClient(Integer now)
  {
    for (int count = 0; client >= 0 && count < 8; ++count)
    {
      char bytes[512];
      const auto size = recv(client, bytes, sizeof(bytes), MSG_TRUNC);
      if (size < 0 && (errno == EAGAIN || errno == EWOULDBLOCK))
        return;
      if (size <= 0 || static_cast<std::size_t>(size) > sizeof(bytes))
      {
        Disconnect();
        return;
      }
      Handle(std::string(bytes, size), now);
    }
  }

  void Handle(const std::string &packet, Integer now)
  {
    std::istringstream input(packet);
    std::string action, epoch, extra;
    if (!(input >> action >> epoch))
      return;
    if (action == "bind" && gateEpoch.empty() && !(input >> extra) && epoch.size() <= 64)
    {
      // Once revoked, a prior instance can never regain the receiver in this world.
      if (retiredEpochs.size() >= 256 || !retiredEpochs.insert(epoch).second)
      {
        Send("rejected binding");
        return;
      }
      gateEpoch = epoch;
      Send("bound " + epoch);
      if (!lastApplied.empty())
        Send(lastApplied);
      return;
    }
    Integer sequence, expires;
    double linear, angular;
    if (action != "lease" || gateEpoch.empty() || epoch != gateEpoch ||
        !(input >> sequence >> expires >> linear >> angular) || (input >> extra) ||
        sequence <= leaseSequence || expires <= now || expires - now > leaseLimit ||
        !std::isfinite(linear) || !std::isfinite(angular) ||
        std::abs(linear) > wheelRadius * maxWheel ||
        std::abs(angular) > 2 * wheelRadius * maxWheel / wheelSeparation)
    {
      Send("rejected lease");
      return;
    }
    leaseSequence = sequence;
    leaseExpiry = expires;
    velocity = {linear, angular};
    lastLease = now;
  }

  void Apply(gz::sim::EntityComponentManager &ecm, Integer now, bool paused)
  {
    const auto drive = !paused && now < leaseExpiry ? velocity : std::pair<double, double>{};
    bool applied = true;
    for (std::size_t i = 0; i < joints.size(); ++i)
    {
      if (joints[i] == gz::sim::kNullEntity || !ecm.HasEntity(joints[i]))
        joints[i] = model.JointByName(ecm, i == 0 ? "left_wheel_joint" : "right_wheel_joint");
      if (joints[i] == gz::sim::kNullEntity)
        applied = false;
    }
    for (std::size_t i = 0; i < joints.size(); ++i)
    {
      auto joint = joints[i];
      if (joint == gz::sim::kNullEntity)
        continue;
      if (!ecm.Component<gz::sim::components::JointPosition>(joint))
        ecm.CreateComponent(joint, gz::sim::components::JointPosition());
      if (!ecm.Component<gz::sim::components::JointVelocity>(joint))
        ecm.CreateComponent(joint, gz::sim::components::JointVelocity());
      const auto turn = drive.second * wheelSeparation * (i == 0 ? -0.5 : 0.5);
      const auto wheel = applied ? (drive.first + turn) / wheelRadius : 0;
      ecm.SetComponentData<gz::sim::components::JointVelocityCmd>(
          joint, {std::clamp(wheel, -maxWheel, maxWheel)});
    }
    const bool moving = applied && (drive.first != 0 || drive.second != 0);
    if (applied && (lastApplied.empty() || moving != lastMoving))
    {
      lastApplied = std::string("applied ") + (moving ? "motion " : "zero ") +
                    std::to_string(Now());
      lastMoving = moving;
      Send(lastApplied);
    }
  }

  std::optional<std::pair<double, double>> ReadWheel(
      const gz::sim::EntityComponentManager &ecm, gz::sim::Entity joint) const
  {
    const auto *position = ecm.Component<gz::sim::components::JointPosition>(joint);
    const auto *speed = ecm.Component<gz::sim::components::JointVelocity>(joint);
    if (!position || position->Data().size() != 1 || !speed || speed->Data().size() != 1)
      return std::nullopt;
    return std::pair{position->Data()[0], speed->Data()[0]};
  }

  void MarkCapture(Clock::duration step, Integer capture)
  {
    std::lock_guard lock(captureMutex);
    captures.try_emplace(Nanoseconds(step), capture);
    while (captures.size() > 2048)
      captures.erase(captures.begin());
  }

  void ResetCapture()
  {
    std::lock_guard lock(captureMutex);
    // Gazebo transport can deliver pre-reset sensor messages with re-used simulation
    // ticks. Their epochs cannot be recovered from the original message.
    ambiguousSensorEpoch = true;
    captures.clear();
    samples = {};
    sequences = {};
    sourceEpoch = std::to_string(Now());
    lastFeedback = Clock::duration::zero();
    odometry = gz::math::DiffDriveOdometry{};
    odometry.SetWheelParams(wheelSeparation, wheelRadius, wheelRadius);
    Disconnect();
  }

  void RecordSample(std::size_t index, const char *stream, const char *frame,
                    Integer time, const std::string &data)
  {
    std::lock_guard lock(captureMutex);
    const auto capture = captures.find(time);
    if (capture == captures.end() || (index != 0 && ambiguousSensorEpoch))
      return;
    auto &sample = samples[index];
    if (time <= sample.first && sequences[index] != 0)
      return;
    ++sequences[index];
    sample = {time, "sample " + sourceEpoch + " " + stream + " " +
        std::to_string(sequences[index]) + " " + std::to_string(time) + " " +
        std::to_string(capture->second) + " " + frame + " " + data};
  }

  void DeliverSamples()
  {
    if (gateEpoch.empty())
      return;
    std::lock_guard lock(captureMutex);
    if (announcedEpoch != sourceEpoch)
    {
      if (!Send("epoch " + sourceEpoch))
        return;
      announcedEpoch = sourceEpoch;
    }
    for (auto &[_, packet] : samples)
      if (!packet.empty() && Send(packet))
        packet.clear();
  }

  static Integer SourceTime(const gz::msgs::Header &header)
  {
    return header.stamp().sec() * 1'000'000'000LL + header.stamp().nsec();
  }

  void OnScan(const gz::msgs::LaserScan &scan)
  {
    if (!scan.header().has_stamp() || scan.ranges_size() <= 0 || scan.ranges_size() > 1024)
      return;
    std::ostringstream data;
    data << std::setprecision(17) << scan.angle_min() << ' ' << scan.angle_step()
         << ' ' << scan.range_min() << ' ' << scan.range_max();
    for (const auto range : scan.ranges())
    {
      if (range == INFINITY)
        data << ' ' << scan.range_max();
      else if (!std::isfinite(range) || range < scan.range_min() || range > scan.range_max())
        data << " unknown";
      else
        data << ' ' << range;
    }
    RecordSample(1, "lidar", "lidar_link", SourceTime(scan.header()), data.str());
  }

  void OnImu(const gz::msgs::IMU &imu)
  {
    if (!imu.header().has_stamp())
      return;
    std::ostringstream data;
    const auto &angular = imu.angular_velocity();
    const auto &linear = imu.linear_acceleration();
    data << std::setprecision(17) << angular.x() << ' ' << angular.y() << ' ' << angular.z()
         << ' ' << linear.x() << ' ' << linear.y() << ' ' << linear.z();
    RecordSample(2, "imu", "imu_link", SourceTime(imu.header()), data.str());
  }

  void PublishOdometry(const gz::sim::UpdateInfo &info, double left, double right)
  {
    const auto simTime = Clock::time_point(info.simTime);
    if (!odometry.Initialized())
    {
      odometry.Init(simTime);
      return;
    }
    odometry.Update(left, right, simTime);
    gz::msgs::Odometry message;
    const auto stamp = gz::sim::convert<gz::msgs::Time>(info.simTime);
    *message.mutable_header()->mutable_stamp() = stamp;
    auto *frame = message.mutable_header()->add_data();
    frame->set_key("frame_id");
    frame->add_value("odom");
    auto *child = message.mutable_header()->add_data();
    child->set_key("child_frame_id");
    child->add_value("base_link");
    auto *pose = message.mutable_pose();
    *pose->mutable_header() = message.header();
    pose->mutable_position()->set_x(odometry.X());
    pose->mutable_position()->set_y(odometry.Y());
    gz::msgs::Set(pose->mutable_orientation(), gz::math::Quaterniond(0, 0, *odometry.Heading()));
    message.mutable_twist()->mutable_linear()->set_x(odometry.LinearVelocity());
    message.mutable_twist()->mutable_angular()->set_z(*odometry.AngularVelocity());
    odomPublisher.Publish(message);
    gz::msgs::Pose_V transforms;
    *transforms.mutable_header()->mutable_stamp() = stamp;
    *transforms.add_pose() = *pose;
    tfPublisher.Publish(transforms);
  }

  gz::sim::Model model;
  std::array<gz::sim::Entity, 2> joints{gz::sim::kNullEntity, gz::sim::kNullEntity};
  gz::math::DiffDriveOdometry odometry;
  gz::transport::Node::Publisher odomPublisher, tfPublisher;
  gz::transport::Node transport;
  double wheelRadius = 0.0, wheelSeparation = 0.0, maxWheel = 0.0;
  int server = -1, client = -1;
  Integer lastLease = 0, leaseSequence = 0, leaseExpiry = 0;
  std::string socketPath, gateEpoch, sourceEpoch, announcedEpoch;
  std::string lastApplied;
  std::set<std::string> retiredEpochs;
  std::pair<double, double> velocity{};
  bool lastMoving = false;
  bool socketBound = false;
  Clock::duration lastFeedback{};
  std::optional<Clock::duration> lastStep;
  std::mutex captureMutex;
  std::map<Integer, Integer> captures;
  std::array<std::pair<Integer, std::string>, 3> samples{};
  std::array<Integer, 3> sequences{};
  bool ambiguousSensorEpoch = false;
};
}  // namespace amr_simulation

GZ_ADD_PLUGIN(amr_simulation::ModeProfile, gz::sim::System,
              gz::sim::ISystemConfigure, gz::sim::ISystemPreUpdate,
              gz::sim::ISystemPostUpdate)
