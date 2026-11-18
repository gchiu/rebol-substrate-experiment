#define _CRT_SECURE_NO_WARNINGS
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "gentexture.hpp"

static void MatMult(Matrix44 &d,const Matrix44 &a,const Matrix44 &b){for(int i=0;i<4;i++)for(int j=0;j<4;j++)d[i][j]=a[i][0]*b[0][j]+a[i][1]*b[1][j]+a[i][2]*b[2][j]+a[i][3]*b[3][j];}
static void MatScale(Matrix44 &d,float sx,float sy,float sz){memset(d,0,sizeof(d));d[0][0]=sx;d[1][1]=sy;d[2][2]=sz;d[3][3]=1;}
static void MatTranslate(Matrix44 &d,float tx,float ty,float tz){MatScale(d,1,1,1);d[3][0]=tx;d[3][1]=ty;d[3][2]=tz;}
static void MatRotateZ(Matrix44 &d,float a){float s=sinf(a),c=cosf(a);MatScale(d,1,1,1);d[0][0]=c;d[0][1]=s;d[1][0]=-s;d[1][1]=c;}
static GenTexture Gradient(uint32_t a,uint32_t b){GenTexture t;t.Init(2,1);t.Data[0].Init(a);t.Data[1].Init(b);return t;}

static bool SaveTGA(const GenTexture &img,const char *name){
  FILE *f=fopen(name,"wb"); if(!f)return false;
  unsigned char h[18]; memset(h,0,sizeof h); h[2]=2; h[12]=img.XRes&255; h[13]=img.XRes>>8; h[14]=img.YRes&255; h[15]=img.YRes>>8; h[16]=32;
  if(fwrite(h,18,1,f)!=1){fclose(f);return false;}
  for(int y=0;y<img.YRes;y++){for(int x=0;x<img.XRes;x++){const Pixel &p=img.Data[y*img.XRes+x];unsigned char q[4]={p.b>>8,p.g>>8,p.r>>8,p.a>>8};fwrite(q,4,1,f);}}
  fclose(f);return true;
}

static uint32_t Hash(const GenTexture &img){uint32_t h=2166136261u;for(int i=0;i<img.NPixels;i++){const Pixel &p=img.Data[i];uint16_t v[4]={p.r,p.g,p.b,p.a};for(int j=0;j<4;j++){h^=v[j]&255;h*=16777619u;h^=v[j]>>8;h*=16777619u;}}return h;}

int main(){
  InitTexgen();
  // Existing OpenKTG operation test: glyph mask is external data, then native ops.
  static const unsigned char glyph[8]={0x7c,0x42,0x42,0x7c,0x48,0x44,0x42,0x42};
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
  SaveTGA(comp,"evidence/openktg-composite.tga");
  SaveTGA(normals,"evidence/openktg-normals.tga");
  SaveTGA(finalTex,"evidence/openktg-sample.tga");
  uint32_t h1=Hash(finalTex);
  // deterministic repeat of the same graph
  GenTexture n2; n2.Init(256,256); n2.Noise(grad,8,8,5,0.55f,123,GenTexture::NoiseDirect|GenTexture::NoiseBandlimit|GenTexture::NoiseNormalize);
  GenTexture c2; c2.Init(256,256); c2.Paste(n2,xform,0,0,1,0,0,1,GenTexture::CombineScreen,0);
  GenTexture nr2; nr2.Init(256,256); nr2.Derive(c2,GenTexture::DeriveNormals,2.0f);
  GenTexture l2; l2.Init(256,256); l2.Bump(c2,nr2,0,0,0.1f,0.2f,0.4f,-1.0f,0.3f,-1.5f,amb,diff,sTRUE);
  GenTexture f2; f2.Init(256,256); f2.Blur(l2,0.003f,0.003f,1,GenTexture::WrapU|GenTexture::WrapV);
  uint32_t h2=Hash(f2);
  printf("OpenKTG sample=%ux%u hash=%08x repeat=%08x equal=%d\n",finalTex.XRes,finalTex.YRes,h1,h2,h1==h2);
  return h1==h2?0:1;
}
