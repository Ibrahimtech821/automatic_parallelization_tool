/* histogram.c : shared counters (needs atomic), plus a printf loop the tool must leave alone */
#include <stdio.h>
#include <omp.h>
#define N 20000000
#define BINS 16

static int data[N];
static long hist[BINS];

void init_data(void) {
    int i;
    #pragma omp parallel for
    for (i = 0; i < N; i++)
        data[i] = (i * 7 + i / 3) % 1000;
}

void build_histogram(void) {
    int i;
    #pragma omp parallel for reduction(+:hist[:16])
    for (i = 0; i < N; i++)
        hist[data[i] % BINS]++;
}

long total_count(void) {
    int b;
    long total = 0;
    #pragma omp parallel for reduction(+:total)
    for (b = 0; b < BINS; b++)
        total += hist[b];
    return total;
}

int main(void) {
    int b;
    int r;
    init_data();
    for (r = 0; r < 10; r++)
        build_histogram();
    for (b = 0; b < BINS; b++)
        printf("%ld ", hist[b]);
    printf("\ntotal = %ld\n", total_count());
    return 0;
}