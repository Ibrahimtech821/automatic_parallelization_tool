/* mandelbrot_scop.c : input for Pluto comparison */
#include <stdio.h>
#define WIDTH 800
#define HEIGHT 800
#define MAX_ITER 200

static int image[HEIGHT][WIDTH];

void mandelbrot_kernel(void) {
    int y, x, iter;
    double cr, ci, zr, zi, tr;
    int count;
#pragma scop
    for (y = 0; y < HEIGHT; y++) {
        for (x = 0; x < WIDTH; x++) {
            cr = (x - WIDTH * 0.5) * (4.0 / WIDTH);
            ci = (y - HEIGHT * 0.5) * (4.0 / HEIGHT);
            zr = 0.0;
            zi = 0.0;
            count = 0;
            for (iter = 0; iter < MAX_ITER; iter++) {
                if (zr * zr + zi * zi <= 4.0) {
                    tr = zr * zr - zi * zi + cr;
                    zi = 2.0 * zr * zi + ci;
                    zr = tr;
                    count += 1;
                }
            }
            image[y][x] = count;
        }
    }
#pragma endscop
}

long total_iterations(void) {
    long total = 0;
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
