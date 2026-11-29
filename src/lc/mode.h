/* lc/mode.h —— 运行形态的定义。
 *
 * 放在头文件里而不是模块里，是为了让 main.c6（不能声明 module）与
 * lc.app 共用同一套值，避免两个文件各写一份 magic number。
 */
#ifndef LC_MODE_H
#define LC_MODE_H

enum LcMode {
    LC_MODE_TUI = 0,
    LC_MODE_HEADLESS = 1,
    LC_MODE_DEMO = 2
};

#endif
