#include <stdio.h>

#define N 10

int main(void)
{
  int a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i * 2;
  }

  for (int i = 0; i < N; i++)
  {
    printf("%d\n", a[i]);
  }

  return 0;
}
