/* vector_ops_scop.c : input for Pluto comparison */
#include <stdio.h>
#define N 10000000

static double a[N], b[N], c[N];

void init_vectors(void) {
    int i;
    for (i = 0; i < N; i++) {
        a[i] = (i % 1000) * 0.001 + 1.0;
        b[i] = ((i * 3) % 1000) * 0.002 + 0.5;
    }
}

void vector_saxpy(void) {
    int i;
#pragma scop
    for (i = 0; i < N; i++) {
        c[i] = 2.5 * a[i] + 1.5 * b[i];
    }
#pragma endscop
}

double dot_product(void) {
    int i;
    double sum = 0.0;
    for (i = 0; i < N; i++) {
        sum += a[i] * c[i];
    }
    return sum;
}

int main(void) {
    int r;
    init_vectors();
    for (r = 0; r < 5; r++) {
        vector_saxpy();
    }
    printf("dot = %.6f\n", dot_product());
    return 0;
}
