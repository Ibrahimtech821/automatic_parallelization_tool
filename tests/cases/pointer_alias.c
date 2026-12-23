#include <stdio.h>

#define N 100

void add_arrays(double *a, double *b, int n)
{
  for (int i = 0; i < n; i++)
  {
    a[i] = a[i] + b[i];
  }
}

int main(void)
{
  double a[N], b[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
    b[i] = i * 2.0;
  }

  add_arrays(a, b, N);
  printf("%.2f\n", a[N - 1]);
  return 0;
}
