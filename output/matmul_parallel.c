/* matmul.c : matrix multiplication. Hot spot: matmul() */
#include <stdio.h>
#include <omp.h>
#define N 700

static double a[N][N], b[N][N], c[N][N];

void init_matrices(void) {
    int i, j;
    #pragma omp parallel for private(j)
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++) {
            a[i][j] = (i + j) % 10 + 1;
            b[i][j] = (i + 2 * j) % 7 + 1;
        }
}

void matmul(void) {
    int i, j, k;
    double sum;
    #pragma omp parallel for private(j, k, sum)
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++) {
            sum = 0.0;
            for (k = 0; k < N; k++)
                sum += a[i][k] * b[k][j];
            c[i][j] = sum;
        }
}

double checksum(void) {
    int i, j;
    double total = 0.0;
    #pragma omp parallel for private(j) reduction(+:total)
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++)
            total += c[i][j];
    return total;
}

int main(void) {
    init_matrices();
    matmul();
    printf("checksum = %.6f\n", checksum());
    return 0;
}