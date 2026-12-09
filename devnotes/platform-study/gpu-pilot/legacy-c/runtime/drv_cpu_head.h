/* Common head of the C drivers (hand-written, model independent). */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#define PILOT_EXPORT __declspec(dllexport)
#else
#define PILOT_EXPORT __attribute__((visibility("default")))
#endif
#if defined(_MSC_VER)
#define PILOT_DEV static __inline
#else
#define PILOT_DEV static inline
#endif
