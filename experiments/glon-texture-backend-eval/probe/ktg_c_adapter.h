#ifndef KTG_C_ADAPTER_H
#define KTG_C_ADAPTER_H
#ifdef __cplusplus
extern "C" {
#endif
/* 256x256 RGBA8 output. Returns 0 on success. */
int ktg_probe_generate(unsigned char *rgba, unsigned int *hash_out);
#ifdef __cplusplus
}
#endif
#endif
