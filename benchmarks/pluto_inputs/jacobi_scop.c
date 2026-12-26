/* jacobi_scop.c : 2D stencil input for Pluto comparison */
#include <stdio.h>
#define N 1000
#define STEPS 100

static double grid[N][N], next[N][N];

void init_grid(void) {
    int i, j;
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++) {
            grid[i][j] = (i == 0) ? 100.0 : 0.0;
            next[i][j] = grid[i][j];
        }
}

void jacobi_run(void) {
    int t, i, j;
#pragma scop
    for (t = 0; t < STEPS; t++) {
        for (i = 1; i < N - 1; i++)
            for (j = 1; j < N - 1; j++)
                next[i][j] = 0.25 * (grid[i-1][j] + grid[i+1][j] + grid[i][j-1] + grid[i][j+1]);
        for (i = 1; i < N - 1; i++)
            for (j = 1; j < N - 1; j++)
                grid[i][j] = next[i][j];
    }
#pragma endscop
}

double checksum(void) {
    int i, j;
    double total = 0.0;
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++)
            total += grid[i][j];
    return total;
}

int main(void) {
    init_grid();
    jacobi_run();
    printf("checksum = %.6f\n", checksum());
    return 0;
}
