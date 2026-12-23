#include <stdio.h>

#define N 1000

int main(void)
{
  double a[N], b[N], c[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
    b[i] = 2.0 * i;
  }

  for (int i = 0; i < N; i++)
  {
    c[i] = a[i] + b[i];
  }

  double sum = 0.0;
  for (int i = 0; i < N; i++)
  {
    sum += c[i];
  }

  printf("%.2f\n", sum);
  return 0;
}
