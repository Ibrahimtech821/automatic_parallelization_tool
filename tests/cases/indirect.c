#include <stdio.h>

#define N 100

int main(void)
{
  int a[N], b[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = 0;
    b[i] = (i * 7) % N;
  }

  for (int i = 0; i < N; i++)
  {
    a[b[i]] = i;
  }

  int sum = 0;
  for (int i = 0; i < N; i++)
  {
    sum += a[i];
  }

  printf("%d\n", sum);
  return 0;
}
