#include <omp.h>
#include <math.h>
#define ceild(n,d)  (((n)<0) ? -((-(n))/(d)) : ((n)+(d)-1)/(d))
#define floord(n,d) (((n)<0) ? -((-(n)+(d)-1)/(d)) : (n)/(d))
#define max(x,y)    ((x) > (y)? (x) : (y))
#define min(x,y)    ((x) < (y)? (x) : (y))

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
  int t1;
 int lb, ub, lbp, ubp, lb2, ub2;
 register int lbv, ubv;
if (N >= 2) {
  for (t1=1;t1<=N-1;t1++) {
    prefix[t1] = prefix[t1 - 1] + a[t1];;
  }
}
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
