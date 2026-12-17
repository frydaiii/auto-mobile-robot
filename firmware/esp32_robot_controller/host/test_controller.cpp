#include "controller.hpp"

#include <cstdio>
#include <limits>

#define check(condition)                                                                                     \
    do {                                                                                                     \
        if (!(condition)) {                                                                                  \
            std::fprintf(stderr, "Line %d: %s\n", __LINE__, #condition);                                     \
            return 1;                                                                                        \
        }                                                                                                    \
    } while (false)

static int rejects_unauthorized_motion_when_renewal_is_reordered() {
    using namespace amr;
    const Id epoch{1}, session{2}, authority{3}, next_authority{4}, original{5}, successor{6};
    RobotController core;
    core.bind(epoch);
    core.inputs(true);
    check(core.permission({epoch, session, authority, 10}, original, 1000) == original);
    check(core.drive({epoch, session, authority, original, 11, {0.2f, 0}, 2720}, 2470));

    // The request arrives just before renewal is eligible. Drive traffic
    // continues on the current window while the laptop waits before retrying.
    const DriveAuthority renewal{epoch, session, authority, 12};
    check(core.permission(renewal, successor, 2499) == Id{});
    check(core.drive({epoch, session, authority, original, 13, {0.2f, 0}, 2750}, 2500));
    check(core.permission(renewal, successor, 2549) == successor);
    check(core.expiry(successor) == 4549);
    check(core.permission(renewal, Id{7}, 2550) == successor);
    check(core.expiry(successor) == 4549);

    // Successful renewal must preserve the newer sequence fence for DRIVE/STOP.
    check(!core.drive({epoch, session, authority, original, 13, {0.4f, 0}, 2799}, 2551));
    check(!core.stop(epoch, 13));
    check(core.output().linear == 0.2f);
    check(core.drive({epoch, session, authority, original, 14, {0.3f, 0}, 2805}, 2555));
    check(core.drive({epoch, session, authority, successor, 15, {0.4f, 0}, 2810}, 2560));
    check(!core.drive({epoch, session, authority, original, 16, {0.2f, 0}, 2811}, 2561));
    check(core.stop(epoch, 17));
    check(core.output().linear == 0.0f);
    check(core.permission(renewal, Id{7}, 2562) == Id{});
    check(core.permission({epoch, session, authority, 18}, Id{7}, 2563) == Id{});
    check(core.permission({epoch, session, next_authority, 16}, Id{7}, 2564) == Id{});
    check(core.permission({epoch, session, next_authority, 19}, Id{7}, 2565) == Id{7});
    return 0;
}

int main() {
    if (rejects_unauthorized_motion_when_renewal_is_reordered())
        return 1;
    using namespace amr;
    const Id first_epoch{1}, second_epoch{2}, session{3}, authority{4}, next_authority{5}, window{6},
        successor{7};
    RobotController core;
    check(core.output().linear == 0 && core.output().angular == 0);
    core.bind(first_epoch);
    check(core.permission({first_epoch, session, authority, 1}, window, 0) == Id{});
    core.inputs(true);
    check(core.permission({first_epoch, session, authority, 1}, window, 0) == window);
    check(core.permission({first_epoch, session, authority, 1}, successor, 10) == window);
    check(core.drive({first_epoch, session, authority, window, 2, {0.2f, 0.1f}, 260}, 10));
    check(core.output().linear == 0.2f);
    check(!core.drive({second_epoch, session, authority, window, 4, {0.3f, 0}, 220}, 20));
    check(!core.drive({first_epoch, session, authority, window, 2, {0.3f, 0}, 400}, 200));
    core.tick(260);
    check(core.output().linear == 0 && core.state() == DriveState::inhibited);
    check(core.permission({first_epoch, session, authority, 3}, window, 261) == Id{});
    check(core.permission({first_epoch, session, next_authority, 4}, window, 261) == window);
    check(core.drive({first_epoch, session, next_authority, window, 5, {0.2f, 0}, 550}, 300));
    check(core.permission({first_epoch, session, next_authority, 6}, successor, 1761) == Id{});

    core.bind(second_epoch);
    check(core.output().linear == 0 && core.state() == DriveState::stopped);
    check(core.permission({second_epoch, session, authority, 1}, window, 1800) == window);
    check(core.permission({second_epoch, session, authority, 2}, successor, 3300) == successor);
    check(core.drive({second_epoch, session, authority, window, 3, {0.1f, 0}, 3350}, 3300));
    check(core.drive({second_epoch, session, authority, successor, 4, {0.2f, 0}, 3350}, 3301));
    check(!core.drive({second_epoch, session, authority, window, 5, {0.3f, 0}, 3350}, 3302));
    check(!core.drive({second_epoch, session, authority, successor, 5, {0.3f, 0}, 3302}, 3302));
    check(!core.drive(
        {second_epoch, session, authority, successor, 6, {std::numeric_limits<float>::infinity(), 0}, 3350},
        3303));
    core.inputs(false);
    check(core.output().linear == 0 && core.state() == DriveState::inhibited);
    check(core.stop(second_epoch, 8));
    check(core.stop(second_epoch, 8));
    return 0;
}
