#include "amr_simulation/profile_core.hpp"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>

#include <sys/stat.h>
#include <unistd.h>

#define check(condition)                                                                           \
  do                                                                                               \
  {                                                                                                \
    if (!(condition))                                                                              \
    {                                                                                              \
      std::fprintf(stderr, "Line %d: %s\n", __LINE__, #condition);                                 \
      return 1;                                                                                    \
    }                                                                                              \
  } while (false)

int main()
{
  using namespace amr_simulation;

  // ValidateBumperPeriod: valid & invalid rates.
  const auto period = ValidateBumperPeriod(50.0);
  check(period == std::chrono::milliseconds(20));
  bool threw = false;
  try
  {
    (void)ValidateBumperPeriod(0.0);
  }
  catch (const std::invalid_argument &)
  {
    threw = true;
  }
  check(threw);
  threw = false;
  try
  {
    (void)ValidateBumperPeriod(std::numeric_limits<double>::quiet_NaN());
  }
  catch (const std::invalid_argument &)
  {
    threw = true;
  }
  check(threw);

  // ValidateWheelConfig: valid & invalid configs.
  ValidateWheelConfig(0.0325, 0.22, 6.28);
  threw = false;
  try
  {
    ValidateWheelConfig(-0.01, 0.22, 6.28);
  }
  catch (const std::invalid_argument &)
  {
    threw = true;
  }
  check(threw);

  // ValidateOwnerOnlySocketPath: valid 0700 dir vs group-readable & relative paths.
  char dirTemplate[] = "/tmp/amr-sim-test-XXXXXX";
  char *dir = mkdtemp(dirTemplate);
  check(dir != nullptr);
  check(chmod(dir, 0700) == 0);
  const std::string sock = std::string(dir) + "/actuator.sock";
  check(ValidateOwnerOnlySocketPath(sock) == sock);
  check(chmod(dir, 0755) == 0);
  threw = false;
  try
  {
    (void)ValidateOwnerOnlySocketPath(sock);
  }
  catch (const std::invalid_argument &)
  {
    threw = true;
  }
  check(threw);
  threw = false;
  try
  {
    (void)ValidateOwnerOnlySocketPath("relative.sock");
  }
  catch (const std::invalid_argument &)
  {
    threw = true;
  }
  check(threw);
  rmdir(dir);

  // ComputeWheelVelocityCmd: applied left/right, clamping, and unapplied zero.
  check(ComputeWheelVelocityCmd(0.1, 0.0, 0.05, 0.2, 10.0, false, false) == 0.0);
  check(std::abs(ComputeWheelVelocityCmd(0.1, 0.2, 0.05, 0.2, 10.0, false, true) - 1.6) < 1e-6);
  check(std::abs(ComputeWheelVelocityCmd(0.1, 0.2, 0.05, 0.2, 10.0, true, true) - 2.4) < 1e-6);
  check(ComputeWheelVelocityCmd(5.0, 0.0, 0.05, 0.2, 6.0, true, true) == 6.0);

  // ParseBindPacket: valid & invalid inputs.
  std::string epoch;
  check(ParseBindPacket("bind epoch-1", epoch) && epoch == "epoch-1");
  check(!ParseBindPacket("bind epoch-1 extra", epoch));
  check(!ParseBindPacket("other epoch-1", epoch));
  check(!ParseBindPacket("bind " + std::string(65, 'a'), epoch));

  // ParseLeasePacket: valid & rejected edge cases.
  LeaseCommand cmd{};
  check(ParseLeasePacket("lease epoch-1 2 1050 0.1 0.2", "epoch-1", 1, 1000, 60, 0.05, 0.2, 10.0,
                         cmd));
  check(cmd.sequence == 2 && cmd.expires == 1050 && std::abs(cmd.linear - 0.1) < 1e-9);
  check(!ParseLeasePacket("lease wrong 3 1050 0.1 0.0", "epoch-1", 2, 1000, 60, 0.05, 0.2, 10.0,
                          cmd));
  check(!ParseLeasePacket("lease epoch-1 2 1050 0.1 0.0", "epoch-1", 2, 1000, 60, 0.05, 0.2, 10.0,
                          cmd));
  check(!ParseLeasePacket("lease epoch-1 3 1200 0.1 0.0", "epoch-1", 2, 1000, 60, 0.05, 0.2, 10.0,
                          cmd));
  check(!ParseLeasePacket("lease epoch-1 3 1050 9.9 0.0", "epoch-1", 2, 1000, 60, 0.05, 0.2, 10.0,
                          cmd));

  // AppendScanRange: infinite, out-of-bounds, NaN, and valid ranges.
  std::ostringstream out;
  AppendScanRange(out, INFINITY, 0.15, 3.0);
  AppendScanRange(out, 0.05, 0.15, 3.0);
  AppendScanRange(out, std::numeric_limits<double>::quiet_NaN(), 0.15, 3.0);
  AppendScanRange(out, 1.5, 0.15, 3.0);
  check(out.str() == " 3 unknown unknown 1.5");
  return 0;
}
