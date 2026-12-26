/* mandelbrot.c : 2D fractal computation (compute-bound, great parallel speedup) */
#include <stdio.h>
#include <omp.h>
#define WIDTH 800
#define HEIGHT 800
#define MAX_ITER 200

static int image[HEIGHT][WIDTH];

void mandelbrot_kernel(void) {
    #pragma omp parallel for collapse(2)
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            double cr = (x - WIDTH * 0.5) * (4.0 / WIDTH);
            double ci = (y - HEIGHT * 0.5) * (4.0 / HEIGHT);
            double zr = 0.0;
            double zi = 0.0;
            int count = 0;
            for (int iter = 0; iter < MAX_ITER; iter++) {
                if (zr * zr + zi * zi <= 4.0) {
                    double tr = zr * zr - zi * zi + cr;
                    zi = 2.0 * zr * zi + ci;
                    zr = tr;
                    count += 1;
                }
            }
            image[y][x] = count;
        }
    }
}

long total_iterations(void) {
    long total = 0;
    #pragma omp parallel for collapse(2) reduction(+:total)
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            total += image[y][x];
        }
    }
    return total;
}

int main(void) {
    mandelbrot_kernel();
    printf("total_iter = %ld\n", total_iterations());
    return 0;
}
