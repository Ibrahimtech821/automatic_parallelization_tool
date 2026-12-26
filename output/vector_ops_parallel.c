/* vector_ops.c : independent vector math + dot product reduction */
#include <stdio.h>
#include <omp.h>
#define N 10000000

static double a[N], b[N], c[N];

void init_vectors(void) {
    int i;
    #pragma omp parallel for
    for (i = 0; i < N; i++) {
        a[i] = (i % 1000) * 0.001 + 1.0;
        b[i] = ((i * 3) % 1000) * 0.002 + 0.5;
    }
}

void vector_saxpy(void) {
    int i;
    #pragma omp parallel for
    for (i = 0; i < N; i++) {
        c[i] = 2.5 * a[i] + 1.5 * b[i];
    }
}

double dot_product(void) {
    int i;
    double sum = 0.0;
    #pragma omp parallel for reduction(+:sum)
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
