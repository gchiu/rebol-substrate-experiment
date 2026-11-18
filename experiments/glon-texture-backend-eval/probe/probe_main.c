#include <stdio.h>
#include <stdlib.h>
#include "ktg_c_adapter.h"
int main(void){unsigned char *p=malloc(256*256*4);unsigned int h=0;if(!p)return 1;if(ktg_probe_generate(p,&h))return 1;printf("%08x\n",h);FILE *f=fopen("openktg-c-adapter.ppm","wb");if(!f)return 1;fprintf(f,"P6\n256 256\n255\n");for(int i=0;i<256*256;i++)fwrite(p+i*4,1,3,f);fclose(f);free(p);return 0;}
