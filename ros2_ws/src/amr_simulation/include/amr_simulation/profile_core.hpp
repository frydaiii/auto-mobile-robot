// Pure host-testable validation, kinematics, and protocol helpers for amr_simulation.
#pragma once

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string>

#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

namespace amr_simulation
{
struct LeaseCommand
{
  std::int64_t sequence = 0;
  std::int64_t expires = 0;
  double linear = 0.0;
  double angular = 0.0;
};

inline std::chrono::steady_clock::duration ValidateBumperPeriod(double rate)
{
  if (!std::isfinite(rate) || rate <= 0.0)
    throw std::invalid_argument("Bumper publish rate must be positive and finite");
  return std::chrono::duration_cast<std::chrono::steady_clock::duration>(
      std::chrono::duration<double>(1.0 / rate));
}

inline void ValidateWheelConfig(double wheelRadius, double wheelSeparation, double maxWheel)
{
  if (!(std::isfinite(wheelRadius) && wheelRadius > 0.0 && std::isfinite(wheelSeparation) &&
        wheelSeparation > 0.0 && std::isfinite(maxWheel) && maxWheel > 0.0))
    throw std::invalid_argument("Invalid mode profile wheel configuration");
}

inline std::string ValidateOwnerOnlySocketPath(const std::string &path)
{
  const auto slash = path.find_last_of('/');
  struct stat info{};
  if (path.empty() || path.front() != '/' || path.size() >= sizeof(sockaddr_un::sun_path) ||
      slash == std::string::npos || lstat(path.substr(0, slash).c_str(), &info) != 0 ||
      !S_ISDIR(info.st_mode) || info.st_uid != getuid() || (info.st_mode & 077))
    throw std::invalid_argument("Mode profile actuator socket requires an owner-only directory");
  return path;
}

inline double ComputeWheelVelocityCmd(double linear, double angular, double wheelRadius,
                                      double wheelSeparation, double maxWheel, bool isRight,
                                      bool applied)
{
  if (!applied)
    return 0.0;
  const double turn = angular * wheelSeparation * (isRight ? 0.5 : -0.5);
  const double wheel = (linear + turn) / wheelRadius;
  return std::clamp(wheel, -maxWheel, maxWheel);
}

inline bool ParseBindPacket(const std::string &packet, std::string &epochOut)
{
  std::istringstream input(packet);
  std::string action, epoch, extra;
  if (!(input >> action >> epoch) || action != "bind" || (input >> extra) || epoch.size() > 64)
    return false;
  epochOut = epoch;
  return true;
}

inline bool ParseLeasePacket(const std::string &packet, const std::string &gateEpoch,
                             std::int64_t leaseSequence, std::int64_t now, std::int64_t leaseLimit,
                             double wheelRadius, double wheelSeparation, double maxWheel,
                             LeaseCommand &out)
{
  std::istringstream input(packet);
  std::string action, epoch, extra;
  std::int64_t sequence = 0;
  std::int64_t expires = 0;
  double linear = 0.0;
  double angular = 0.0;
  if (!(input >> action >> epoch) || action != "lease" || gateEpoch.empty() ||
      epoch != gateEpoch || !(input >> sequence >> expires >> linear >> angular) ||
      (input >> extra) || sequence <= leaseSequence || expires <= now ||
      expires - now > leaseLimit || !std::isfinite(linear) || !std::isfinite(angular) ||
      std::abs(linear) > wheelRadius * maxWheel ||
      std::abs(angular) > 2.0 * wheelRadius * maxWheel / wheelSeparation)
    return false;
  out = LeaseCommand{sequence, expires, linear, angular};
  return true;
}

inline void AppendScanRange(std::ostringstream &data, double range, double rangeMin,
                            double rangeMax)
{
  if (range == INFINITY)
    data << ' ' << rangeMax;
  else if (!std::isfinite(range) || range < rangeMin || range > rangeMax)
    data << " unknown";
  else
    data << ' ' << range;
}
}  // namespace amr_simulation
