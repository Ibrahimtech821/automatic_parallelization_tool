/* prefix_sum_scop.c : input for Pluto comparison */
#include <stdio.h>
#define N 10000000

static double a[N], prefix[N];

void init_array(void) {
    for (int i = 0; i < N; i++) {
        a[i] = (i % 100) * 0.01;
    }
}

void compute_prefix_sum(void) {
    int i;
    prefix[0] = a[0];
#pragma scop
    for (i = 1; i < N; i++) {
        prefix[i] = prefix[i - 1] + a[i];
    }
#pragma endscop
}

double checksum(void) {
    double total = 0.0;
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
