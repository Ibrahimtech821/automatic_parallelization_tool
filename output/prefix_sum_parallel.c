/* prefix_sum.c : running sum with loop-carried dependency (must be skipped!) */
#include <stdio.h>
#include <omp.h>
#define N 10000000

static double a[N], prefix[N];

void init_array(void) {
    #pragma omp parallel for
    for (int i = 0; i < N; i++) {
        a[i] = (i % 100) * 0.01;
    }
}

void compute_prefix_sum(void) {
    prefix[0] = a[0];
    for (int i = 1; i < N; i++) {
        prefix[i] = prefix[i - 1] + a[i];
    }
}

double checksum(void) {
    double total = 0.0;
    #pragma omp parallel for reduction(+:total)
    for (int i = 0; i < N; i++) {
        total += prefix[i];
    }
    return total;
}

int main(void) {
    init_array();
    compute_prefix_sum();
    printf("last = %.6f checksum = %.6f\n", prefix[N - 1], checksum());
    return 0;
}
