#include <stdio.h>

#define N 100

int main(void)
{
  int a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < N - 1; i++)
  {
    a[i] = a[i + 1];
  }

  printf("%d\n", a[0]);
  return 0;
}
