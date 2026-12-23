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
  int t1, t2, t3, t4, t5, t6, t7;
 int lb, ub, lbp, ubp, lb2, ub2;
 register int lbv, ubv;
if (N >= 1) {
  lbp=0;
  ubp=floord(N-1,32);
#pragma omp parallel for private(lbv,ubv,t3,t4,t5,t6,t7)
  for (t2=lbp;t2<=ubp;t2++) {
    for (t3=0;t3<=floord(N-1,32);t3++) {
      for (t4=32*t2;t4<=min(N-1,32*t2+31);t4++) {
        lbv=32*t3;
        ubv=min(N-1,32*t3+31);
#pragma ivdep
#pragma vector always
        for (t5=lbv;t5<=ubv;t5++) {
          c[t4][t5] = 0.0;;
        }
      }
    }
  }
  lbp=0;
  ubp=floord(N-1,32);
#pragma omp parallel for private(lbv,ubv,t3,t4,t5,t6,t7)
  for (t2=lbp;t2<=ubp;t2++) {
    for (t3=0;t3<=floord(N-1,32);t3++) {
      for (t4=0;t4<=floord(N-1,32);t4++) {
        for (t5=32*t2;t5<=(min(N-1,32*t2+31))-7;t5+=8) {
          for (t6=32*t4;t6<=(min(N-1,32*t4+31))-7;t6+=8) {
            lbv=32*t3;
            ubv=min(N-1,32*t3+31);
#pragma ivdep
#pragma vector always
            for (t7=lbv;t7<=ubv;t7++) {
              c[t5][t7] += a[t5][t6] * b[t6][t7];;
              c[(t5+1)][t7] += a[(t5+1)][t6] * b[t6][t7];;
              c[(t5+2)][t7] += a[(t5+2)][t6] * b[t6][t7];;
              c[(t5+3)][t7] += a[(t5+3)][t6] * b[t6][t7];;
              c[(t5+4)][t7] += a[(t5+4)][t6] * b[t6][t7];;
              c[(t5+5)][t7] += a[(t5+5)][t6] * b[t6][t7];;
              c[(t5+6)][t7] += a[(t5+6)][t6] * b[t6][t7];;
              c[(t5+7)][t7] += a[(t5+7)][t6] * b[t6][t7];;
              c[t5][t7] += a[t5][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+1)] * b[(t6+1)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+1)] * b[(t6+1)][t7];;
              c[t5][t7] += a[t5][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+2)] * b[(t6+2)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+2)] * b[(t6+2)][t7];;
              c[t5][t7] += a[t5][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+3)] * b[(t6+3)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+3)] * b[(t6+3)][t7];;
              c[t5][t7] += a[t5][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+4)] * b[(t6+4)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+4)] * b[(t6+4)][t7];;
              c[t5][t7] += a[t5][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+5)] * b[(t6+5)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+5)] * b[(t6+5)][t7];;
              c[t5][t7] += a[t5][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+6)] * b[(t6+6)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+6)] * b[(t6+6)][t7];;
              c[t5][t7] += a[t5][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+1)][t7] += a[(t5+1)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+2)][t7] += a[(t5+2)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+3)][t7] += a[(t5+3)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+4)][t7] += a[(t5+4)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+5)][t7] += a[(t5+5)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+6)][t7] += a[(t5+6)][(t6+7)] * b[(t6+7)][t7];;
              c[(t5+7)][t7] += a[(t5+7)][(t6+7)] * b[(t6+7)][t7];;
            }
          }
          for (;t6<=min(N-1,32*t4+31);t6++) {
            lbv=32*t3;
            ubv=min(N-1,32*t3+31);
#pragma ivdep
#pragma vector always
            for (t7=lbv;t7<=ubv;t7++) {
              c[t5][t7] += a[t5][t6] * b[t6][t7];;
              c[(t5+1)][t7] += a[(t5+1)][t6] * b[t6][t7];;
              c[(t5+2)][t7] += a[(t5+2)][t6] * b[t6][t7];;
              c[(t5+3)][t7] += a[(t5+3)][t6] * b[t6][t7];;
              c[(t5+4)][t7] += a[(t5+4)][t6] * b[t6][t7];;
              c[(t5+5)][t7] += a[(t5+5)][t6] * b[t6][t7];;
              c[(t5+6)][t7] += a[(t5+6)][t6] * b[t6][t7];;
              c[(t5+7)][t7] += a[(t5+7)][t6] * b[t6][t7];;
            }
          }
        }
        for (;t5<=min(N-1,32*t2+31);t5++) {
          for (t6=32*t4;t6<=min(N-1,32*t4+31);t6++) {
            lbv=32*t3;
            ubv=min(N-1,32*t3+31);
#pragma ivdep
#pragma vector always
            for (t7=lbv;t7<=ubv;t7++) {
              c[t5][t7] += a[t5][t6] * b[t6][t7];;
            }
          }
        }
      }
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
