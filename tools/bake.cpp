// Offline rectangular light sampler. Input facets use metres, Y up, U cross V = normal.
// Compile as a shared library with Embree 4 and OpenMP. Not part of the game build.
#include <embree4/rtcore.h>
#include <cmath>
#include <algorithm>
#include <cstdint>
using std::max;
using std::min;
struct V {
    float x,y,z;
    V operator+(V b)const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(float f)const {return {x*f,y*f,z*f};}
    float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    V unit()const{return *this*(1.f/sqrtf(dot(*this)));}
};
struct Face { V o,u,v; float x,y,w,h,shadow; };
struct Sampler{
    RTCScene scene;
    uint32_t seed;
    float randf(){
        seed=1664525u*seed+1013904223u;
        return (seed>>8)*(1.f/16777216);
    }
    bool visible(V p,V d,float len){
        RTCRay r={p.x,p.y,p.z,.0004f,d.x,d.y,d.z,0,len,~0u,0,0};
        rtcOccluded1(scene,&r);
        return r.tfar>=0;
    }
    float window(V p,V n,V c,V u,V v){
        V d=c-p;
        if(n.dot(d)+.5f*(fabsf(n.dot(u))+fabsf(n.dot(v)))<=0)return 0;
        float light=0;
        for(int i=0;i<16;i++){
            V l=d+u*(((i%4)+randf())/4-.5f)+v*(((i/4)+randf())/4-.5f);
            float r2=l.dot(l),cosine=n.dot(l)/sqrtf(r2);
            if(cosine>0 && visible(p,l,.9999f)) light+=cosine/(r2+1.65f);
        }
        return light/16;
    }
    float lamp(V p,V n,V c){
        V d=c-p;
        float d2=d.dot(d);
        if(n.dot(d)<-.1f || d2>20)return 0;
        float light=0;
        for(int i=0;i<6;i++){
            V l=d+V{(randf()-.5f)*.28f,0,(randf()-.5f)*.28f};
            if(visible(p,l,.9999f))light+=max(n.dot(l),0.f);
        }
        return light/((d2+.33f)*sqrtf(d2+.01f)*6.f);
    }
    V shade(V p,V u,V v,V n){
        p=p+n*.002f;
        // Cosine-weighted short and long range occlusion.
        float ao=0;
        for(int i=0;i<32;i++){
            float t=(i+randf())/32, a=6.283185f*randf();
            V l=(u*cosf(a)+v*sinf(a))*sqrtf(t)+n*sqrtf(1-t);
            ao+=visible(p,l,.04f+1.4f*powf(randf(),2.f));
        }
        ao=ao/32.f;
        float sky=window(p,n,{2.34f,1.21f,-.24f},{2.54f,0,0},{0,2.2f,0})*9.8f
            +window(p,n,{8.43f,1.55f,2.05f},{0,0,2.26f},{0,1.34f,0})*7.5f;
        float sun=0;
        V sun_dir={-.48f,.72f,-1};
        if (n.dot(sun_dir)>0){
            for(int i=0;i<12;i++){
                V l=sun_dir+V{(randf()-.5f)*.084f,(randf()-.5f)*.084f,0};
                if(visible(p,l,10)) sun+=max(0.f,l.dot(n));
            }
            // The frosted panes scatter the direct beam on the apartment side.
            sun*=(p.z>0.f && p.x<4.74f ? .043f : .255f);
        }
        float warm=lamp(p,n,{1.53f,2.39f,5.76f})*1.66f+lamp(p,n,{3.91f,2.39f,6.25f})*.84f;
        // The fabric shades diffuse the bedside lights. They are excluded from the blockers.
        if (p.z < 3.7f) warm += lamp(p,n,{.48f,1.085f,.457f})*.92f + lamp(p,n,{5.168f,1.049f,.382f})*.82f;
        float cool=lamp(p,n,{6.47f,2.38f,5.72f})*1.26f;
        float north=std::clamp((4.4f-p.z)/4.4f,0.f,1.f);
        float bounce=(.105f+north*.105f + (p.z>4.3f?.014f:0.f))*(1.f-n.y*.17f);
        V base=V{.95f,.93f,.87f}*bounce;
        if(p.z<-.07f)base={.61f,.65f,.69f};
        V irradiance=base*(.08f+.92f*ao*ao)+
                     (V{.74f,.90f,1.08f}*sky+V{1,.92f,.82f}*sun+
                      V{1,.69f,.40f}*warm+V{.79f,1,.91f}*cool)*(.4f+.6f*ao);
        return irradiance;
    }
};
struct Sample { V position,normal; };
extern "C" void bake(Face* faces,int count,V *pixels,int size,
                      V *triangles, int ntri, Sample *samples, int nsample, V *illumination){
    auto device=rtcNewDevice(nullptr);
    auto scene=rtcNewScene(device);
    auto geom=rtcNewGeometry(device,RTC_GEOMETRY_TYPE_QUAD);
    V *verts=(V*)rtcSetNewGeometryBuffer(geom,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,12,count*4);
    unsigned *idx=(unsigned*)rtcSetNewGeometryBuffer(geom,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT4,16,count);
    for(int i=0;i<count;i++){
        auto f=faces[i];
        for(int j=0;j<4;j++){
            int k=4*i+j;
            idx[k]=f.shadow?k:4*i;
            verts[k]=f.o+f.u*float(j==1||j==2)+f.v*float(j>1);
        }
    }
    rtcCommitGeometry(geom);rtcAttachGeometry(scene,geom);rtcReleaseGeometry(geom);
    if(ntri){
        auto props=rtcNewGeometry(device,RTC_GEOMETRY_TYPE_TRIANGLE);
        rtcSetSharedGeometryBuffer(props,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,triangles,0,sizeof(V),ntri*3);
        auto indices=(unsigned*)rtcSetNewGeometryBuffer(props,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT3,12,ntri);
        for(int i=0;i<3*ntri;i++)indices[i]=i;
        rtcCommitGeometry(props);rtcAttachGeometry(scene,props);rtcReleaseGeometry(props);
    }
    rtcCommitScene(scene);
    #pragma omp parallel for schedule(dynamic,256)
    for(int i=0;i<nsample;i++){
        V n=samples[i].normal;
        V axis=fabsf(n.x)<.8f ? V{1,0,0} : V{0,1,0};
        V u=n.cross(axis).unit(),v=n.cross(u);
        Sampler s{scene,5278u+uint32_t(i)*51871u};
        V color={0,0,0};
        for(int k=0;k<3;k++)color=color+s.shade(samples[i].position,u,v,n);
        illumination[i]=color*(1.f/3.f);
    }
    #pragma omp parallel for schedule(dynamic,1)
    for (int i=0;i<count;i++){
        auto f=faces[i];
        V u=f.u.unit(),v=f.v.unit(),n=u.cross(v).unit();
        for(int y=0;y<f.h;y++)for(int x=0;x<f.w;x++){
            int pos=(int(f.y)+y)*size+int(f.x)+x;
            Sampler s{scene, 194572u+uint32_t(pos)*18531u};
            V p=f.o+f.u*((x+.5f)/f.w)+f.v*((y+.5f)/f.h);
            pixels[pos]=s.shade(p,u,v,n);
        }
    }
    rtcReleaseScene(scene);rtcReleaseDevice(device);
}
