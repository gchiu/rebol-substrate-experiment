#include <stdint.h>
#include <string.h>
#include <math.h>
#include "ktg_c_adapter.h"
#include "gentexture.hpp"

static void MatMult(Matrix44 &d,const Matrix44 &a,const Matrix44 &b){for(int i=0;i<4;i++)for(int j=0;j<4;j++)d[i][j]=a[i][0]*b[0][j]+a[i][1]*b[1][j]+a[i][2]*b[2][j]+a[i][3]*b[3][j];}
static void MatScale(Matrix44 &d,float sx,float sy,float sz){memset(d,0,sizeof(d));d[0][0]=sx;d[1][1]=sy;d[2][2]=sz;d[3][3]=1;}
static void MatTranslate(Matrix44 &d,float tx,float ty,float tz){MatScale(d,1,1,1);d[3][0]=tx;d[3][1]=ty;d[3][2]=tz;}
static void MatRotateZ(Matrix44 &d,float a){float s=sinf(a),c=cosf(a);MatScale(d,1,1,1);d[0][0]=c;d[0][1]=s;d[1][0]=-s;d[1][1]=c;}
static GenTexture Gradient(uint32_t a,uint32_t b){GenTexture t;t.Init(2,1);t.Data[0].Init(a);t.Data[1].Init(b);return t;}
static uint32_t Hash8(const unsigned char *p,int n){uint32_t h=2166136261u;while(n--){h^=*p++;h*=16777619u;}return h;}

extern "C" int ktg_probe_generate(unsigned char *rgba,unsigned int *hash_out)
{
  static const unsigned char glyph[8]={0x7c,0x42,0x42,0x7c,0x48,0x44,0x42,0x42};
  InitTexgen();
  GenTexture glyphTex; glyphTex.Init(256,256);
  for(int y=0;y<8;y++)for(int x=0;x<8;x++)for(int sy=0;sy<32;sy++)for(int sx=0;sx<32;sx++){
    int on=(glyph[y]>>(7-x))&1; Pixel &p=glyphTex.Data[(y*32+sy)*256+x*32+sx]; p.Init(on?255:0,on?255:0,on?255:0,255);
  }
  GenTexture grad=Gradient(0xff000000,0xffffffff);
  GenTexture noise; noise.Init(256,256); noise.Noise(grad,8,8,5,0.55f,123,GenTexture::NoiseDirect|GenTexture::NoiseBandlimit|GenTexture::NoiseNormalize);
  Matrix44 m1,m2,m3; MatTranslate(m1,-0.5f,-0.5f,0); MatScale(m2,1.7f,0.55f,1); MatMult(m3,m2,m1); MatRotateZ(m1,0.22f*sPI2F); MatMult(m2,m1,m3); MatTranslate(m1,0.5f,0.5f,0); MatMult(m3,m1,m2);
  GenTexture xform; xform.Init(256,256); xform.CoordMatrixTransform(glyphTex,m3,GenTexture::WrapU|GenTexture::WrapV|GenTexture::FilterBilinear);
  GenTexture comp; comp.Init(256,256); comp.Paste(noise,xform,0,0,1,0,0,1,GenTexture::CombineScreen,0);
  GenTexture normals; normals.Init(256,256); normals.Derive(comp,GenTexture::DeriveNormals,2.0f);
  Pixel amb,diff; amb.Init(30,34,38,255); diff.Init(210,220,230,255);
  GenTexture lit; lit.Init(256,256); lit.Bump(comp,normals,0,0,0.1f,0.2f,0.4f,-1.0f,0.3f,-1.5f,amb,diff,sTRUE);
  GenTexture finalTex; finalTex.Init(256,256); finalTex.Blur(lit,0.003f,0.003f,1,GenTexture::WrapU|GenTexture::WrapV);
  for(int i=0;i<256*256;i++){const Pixel &p=finalTex.Data[i];rgba[i*4+0]=p.r>>8;rgba[i*4+1]=p.g>>8;rgba[i*4+2]=p.b>>8;rgba[i*4+3]=p.a>>8;}
  if(hash_out)*hash_out=Hash8(rgba,256*256*4);
  return 0;
}
