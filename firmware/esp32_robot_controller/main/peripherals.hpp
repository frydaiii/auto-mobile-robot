#pragma once

#include "driver/i2c_master.h"
#include "driver/pulse_cnt.h"
#include "endpoint.hpp"

namespace amr {

class Peripherals {
  public:
    bool start();
    void sample(RobotEndpoint &endpoint, std::uint64_t now);
    bool drive(DriveOutput output);
    bool stop();

  private:
    bool start_bus();
    bool start_sensors();
    void sample_lidar(RobotEndpoint &endpoint, std::uint64_t now);
    void sample_motion(RobotEndpoint &endpoint, std::uint64_t now);

    i2c_master_bus_handle_t bus_{};
    i2c_master_dev_handle_t motor_{}, imu_{};
    pcnt_unit_handle_t left_counter_{}, right_counter_{};
    LidarReceiver lidar_{CONFIG_AMR_LIDAR_OFFSET_BINS};
    Encoder left_{CONFIG_AMR_LEFT_COUNTS,
#ifdef CONFIG_AMR_LEFT_REVERSED
                  -1
#else
                  1
#endif
    };
    Encoder right_{CONFIG_AMR_RIGHT_COUNTS,
#ifdef CONFIG_AMR_RIGHT_REVERSED
                   -1
#else
                   1
#endif
    };
    std::uint64_t next_motion_{};
};

} // namespace amr
