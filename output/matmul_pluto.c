#include <omp.h>
#include <math.h>
#define ceild(n,d)  (((n)<0) ? -((-(n))/(d)) : ((n)+(d)-1)/(d))
#define floord(n,d) (((n)<0) ? -((-(n)+(d)-1)/(d)) : (n)/(d))
#define max(x,y)    ((x) > (y)? (x) : (y))
#define min(x,y)    ((x) < (y)? (x) : (y))

/* matmul.c : matrix multiplication. Hot spot: matmul() */
#include <stdio.h>
#define N 700

static double a[N][N], b[N][N], c[N][N];

void init_matrices(void) {
    int i, j;
    for (i = 0; i < N; i++)
        for (j = 0; j < N; j++) {
            a[i][j] = (i + j) % 10 + 1;
            b[i][j] = (i + 2 * j) % 7 + 1;
        }
}

void matmul(void) {
    int i, j, k;
    double sum;
  int t1, t2, t3, t4;
 int lb, ub, lbp, ubp, lb2, ub2;
 register int lbv, ubv;
if (N >= 1) {
  for (t1=0;t1<=N-1;t1++) {
    for (t2=0;t2<=N-1;t2++) {
      sum = 0.0;;
      for (t4=0;t4<=N-1;t4++) {
        sum += a[t1][t4] * b[t4][t2];;
      }
      c[t1][t2] = sum;;
    }
  }
}
}

double checksum(void) {
    int i, j;
    double total = 0.0;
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
