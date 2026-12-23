#include <stdio.h>

#define N 100

int main(void)
{
  int a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < 40; i++)
  {
    a[2 * i] = a[i];
  }

  printf("%d\n", a[20]);
  return 0;
}
