/* lc/str.h —— S()/SS() 两个零成本视图宏。
 *
 * 裸字面量转 char[:] 会把结尾 NUL 也算进长度；S() 用 sizeof-1 给出真实
 * 字符数。SS() 是同一个视图的 Str 包装。C6 的 import 不传递宏，所以每个
 * 用到它的模块自己 #include 一次。
 */
#ifndef LC_STR_H
#define LC_STR_H

#define S(lit) ((char[:]){ (char *)(lit), (int)(sizeof(lit) - 1) })
#define SS(lit) ((Str){ S(lit) })

#endif
