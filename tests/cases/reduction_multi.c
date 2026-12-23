#include <stdio.h>

#define N 20

int main(void)
{
  double a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = 1.0 + (i % 4) * 0.1;
  }

  double prod = 1.0;
  double mx = a[0];

  for (int i = 0; i < N; i++)
  {
    prod *= a[i];
    if (a[i] > mx) mx = a[i];
  }

  printf("%.6f %.6f\n", prod, mx);
  return 0;
}
