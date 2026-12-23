#include <stdio.h>

#define N 100

int main(void)
{
  double a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 1; i < N; i++)
  {
    a[i] = a[i - 1] + 1.0;
  }

  printf("%.2f\n", a[N - 1]);
  return 0;
}
