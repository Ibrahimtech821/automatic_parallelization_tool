#include <omp.h>
#include <math.h>
#define ceild(n,d)  (((n)<0) ? -((-(n))/(d)) : ((n)+(d)-1)/(d))
#define floord(n,d) (((n)<0) ? -((-(n)+(d)-1)/(d)) : (n)/(d))
#define max(x,y)    ((x) > (y)? (x) : (y))
#define min(x,y)    ((x) < (y)? (x) : (y))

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
  int t1, t2;
 int lb, ub, lbp, ubp, lb2, ub2;
 register int lbv, ubv;
if (N >= 1) {
  lbp=0;
  ubp=floord(N-1,32);
#pragma omp parallel for private(lbv,ubv,t2)
  for (t1=lbp;t1<=ubp;t1++) {
    lbv=32*t1;
    ubv=min(N-1,32*t1+31);
#pragma ivdep
#pragma vector always
    for (t2=lbv;t2<=ubv;t2++) {
      c[t2] = 2.5 * a[t2] + 1.5 * b[t2];;
    }
  }
}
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
