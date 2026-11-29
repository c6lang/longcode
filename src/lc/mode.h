/* lc/mode.h —— 运行形态与 CLI 动作。 */
#ifndef LC_MODE_H
#define LC_MODE_H

enum LcMode {
    LC_MODE_TUI = 0,
    LC_MODE_HEADLESS = 1,
    LC_MODE_DEMO = 2
};

enum LcAction {
    LC_ACTION_RUN = 0,
    LC_ACTION_VERSION = 1,
    LC_ACTION_USAGE = 2
};

#endif
