#include <stdio.h>

#define N 1000

int main(void)
{
  double a[N];
  double sum = 0.0;

  for (int i = 0; i < N; i++)
  {
    a[i] = i + 1.0;
  }

  for (int i = 0; i < N; i++)
  {
    sum += a[i];
  }

  printf("%.2f\n", sum);
  return 0;
}
