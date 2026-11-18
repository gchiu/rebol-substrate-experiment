#include <jni.h>
#include <stdlib.h>
#include <unistd.h>

JNIEXPORT void JNICALL
Java_com_glon_gcs8_NativeLoader_nativeSetRoot(JNIEnv *env, jclass cls, jstring root, jstring scene)
{
    const char *r = (*env)->GetStringUTFChars(env, root, 0);
    const char *s = (*env)->GetStringUTFChars(env, scene, 0);
    if (r) { setenv("GLON_ROOT", r, 1); chdir(r); }
    if (s) setenv("GCS_CONFIG", s, 1);
    if (r) (*env)->ReleaseStringUTFChars(env, root, r);
    if (s) (*env)->ReleaseStringUTFChars(env, scene, s);
    (void)cls;
}
