#include <stdio.h>
#include <math.h>

#define N 1000

int main(void)
{
  double a[N], b[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = (i + 1) * 0.01;
  }

  for (int i = 0; i < N; i++)
  {
    b[i] = sin(a[i]) + sqrt(a[i]);
  }

  double sum = 0.0;
  for (int i = 0; i < N; i++)
  {
    sum += b[i];
  }

  printf("%.6f\n", sum);
  return 0;
}
