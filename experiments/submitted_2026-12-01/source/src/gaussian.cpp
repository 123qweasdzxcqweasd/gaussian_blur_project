// Educational CPU Gaussian filtering. All implementations use float32,
// identical kernels, replicate borders, and out-of-place output.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <omp.h>

#if defined(_WIN32)
#define GB_EXPORT extern "C" __declspec(dllexport)
#else
#define GB_EXPORT extern "C" __attribute__((visibility("default")))
#endif

static int clamp_index(int i, int n) {
    return std::max(0, std::min(i, n - 1));
}

// V0: conventional direct 2-D convolution; no deliberate de-optimization.
static void direct(const float* src, float* dst, int w, int h,
                   const float* kernel, int k) {
    const int r = k / 2;
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f;
            const bool interior = y >= r && y < h-r && x >= r && x < w-r;
            if (interior) {
                for (int j = 0; j < k; ++j) {
                    const float* s = src + std::size_t(y+j-r)*w+x-r;
                    const float* g = kernel + j*k;
                    for (int i = 0; i < k; ++i) sum += g[i]*s[i];
                }
            } else {
                for (int j = 0; j < k; ++j) {
                    const float* s = src + std::size_t(clamp_index(y+j-r,h))*w;
                    for (int i = 0; i < k; ++i)
                        sum += kernel[j*k+i]*s[clamp_index(x+i-r,w)];
                }
            }
            dst[std::size_t(y)*w+x] = sum;
        }
    }
}

// V1: separability alone. The k-loop remains innermost (per-pixel reduction).
static void separable(const float* src, float* dst, float* tmp,
                      int w, int h, const float* g, int k) {
    const int r = k/2;
    for (int y = 0; y < h; ++y) {
        const float* s = src + std::size_t(y)*w;
        float* t = tmp + std::size_t(y)*w;
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f;
            if (x >= r && x < w-r) {
                for (int i = 0; i < k; ++i) sum += g[i]*s[x+i-r];
            } else {
                for (int i = 0; i < k; ++i)
                    sum += g[i]*s[clamp_index(x+i-r,w)];
            }
            t[x] = sum;
        }
    }
    for (int y = 0; y < h; ++y) {
        float* d = dst + std::size_t(y)*w;
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f;
            for (int j = 0; j < k; ++j)
                sum += g[j]*tmp[std::size_t(clamp_index(y+j-r,h))*w+x];
            d[x] = sum;
        }
    }
}

// Move independent x outputs into the innermost loop. This gives contiguous
// accesses and legal SIMD without reordering each output's k summation.
static void horizontal_stream(const float* s, float* d, int w,
                              const float* g, int k) {
    const int r = k/2;
    std::fill(d,d+w,0.0f);
    if (w < k) {
        for (int i = 0; i < k; ++i)
            for (int x = 0; x < w; ++x)
                d[x] += g[i]*s[clamp_index(x+i-r,w)];
        return;
    }
    for (int i = 0; i < k; ++i) {
        const float a = g[i];
        const int off = i-r;
        for (int x = 0; x < r; ++x) d[x] += a*s[clamp_index(x+off,w)];
        #pragma omp simd
        for (int x = r; x < w-r; ++x) d[x] += a*s[x+off];
        for (int x = w-r; x < w; ++x) d[x] += a*s[clamp_index(x+off,w)];
    }
}

// V1S: full-frame separable storage + streaming/SIMD loops, for attribution.
static void streaming(const float* src, float* dst, float* tmp,
                      int w,int h,const float* g,int k) {
    const int r=k/2;
    for (int y=0;y<h;++y)
        horizontal_stream(src+std::size_t(y)*w,tmp+std::size_t(y)*w,w,g,k);
    for (int y=0;y<h;++y) {
        float* d=dst+std::size_t(y)*w;
        std::fill(d,d+w,0.0f);
        for (int j=0;j<k;++j) {
            const float* t=tmp+std::size_t(clamp_index(y+j-r,h))*w;
            const float a=g[j];
            #pragma omp simd
            for (int x=0;x<w;++x) d[x]+=a*t[x];
        }
    }
}

// A stripe needs only tile+k-1 horizontal rows. Overlapping halos are explicitly
// recomputed; no shared intermediate rows are written by different threads.
static void stripe(const float* src,float* dst,float* scratch,
                   int w,int h,const float* g,int k,int y0,int y1) {
    const int r=k/2;
    const int rows=y1-y0+k-1;
    for(int q=0;q<rows;++q) {
        const float* s=src+std::size_t(clamp_index(y0-r+q,h))*w;
        horizontal_stream(s,scratch+std::size_t(q)*w,w,g,k);
    }
    for(int y=y0;y<y1;++y) {
        float* d=dst+std::size_t(y)*w;
        std::fill(d,d+w,0.0f);
        for(int j=0;j<k;++j) {
            const float* t=scratch+std::size_t(y-y0+j)*w;
            const float a=g[j];
            #pragma omp simd
            for(int x=0;x<w;++x) d[x]+=a*t[x];
        }
    }
}

// IDs: 0 direct, 1 separable, 2 tiled, 3 tiled+OpenMP, 4 streaming full-frame.
GB_EXPORT std::size_t gb_workspace_floats(int w,int h,int k,int variant,
                                         int threads,int tile) {
    if(w<1 || h<1 || k<1 || threads<1 || tile<1) return 0;
    if(variant==1 || variant==4) return std::size_t(w)*h;
    if(variant==2 || variant==3)
        return std::size_t(w)*(std::min(tile,h)+k-1)*(variant==3 ? threads : 1);
    return 1;
}

GB_EXPORT int gb_run(const float* src,float* dst,float* workspace,
                     int w,int h,const float* g,const float* g2,int k,
                     int variant,int threads,int tile) {
    if(!src || !dst || !workspace || !g || !g2 || src==dst || w<1 || h<1 ||
       k<1 || k%2==0 || threads<1 || tile<1 || variant<0 || variant>4) return -1;
    if(variant==0) direct(src,dst,w,h,g2,k);
    else if(variant==1) separable(src,dst,workspace,w,h,g,k);
    else if(variant==4) streaming(src,dst,workspace,w,h,g,k);
    else {
        const int nstripes=(h+tile-1)/tile;
        const std::size_t stride=std::size_t(w)*(std::min(tile,h)+k-1);
        if(variant==2) {
            for(int b=0;b<nstripes;++b)
                stripe(src,dst,workspace,w,h,g,k,b*tile,std::min(h,(b+1)*tile));
        } else {
            #pragma omp parallel for schedule(static) num_threads(threads)
            for(int b=0;b<nstripes;++b)
                stripe(src,dst,workspace+std::size_t(omp_get_thread_num())*stride,
                       w,h,g,k,b*tile,std::min(h,(b+1)*tile));
        }
    }
    return 0;
}

GB_EXPORT const char* gb_compiler() { return __VERSION__; }
