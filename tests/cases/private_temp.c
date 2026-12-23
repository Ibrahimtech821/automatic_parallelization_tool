#include <stdio.h>

#define N 1000

int main(void)
{
  double a[N], c[N];
  double t = 0.0;

  for (int i = 0; i < N; i++)
  {
    a[i] = i * 0.5;
  }

  for (int i = 0; i < N; i++)
  {
    t = a[i] * 2.0;
    c[i] = t + 1.0;
  }

  double sum = 0.0;
  for (int i = 0; i < N; i++)
  {
    sum += c[i];
  }

  printf("%.2f\n", sum);
  return 0;
}
