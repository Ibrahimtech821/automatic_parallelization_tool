#include <stdio.h>

#define N 100

int main(void)
{
  int a[N];
  int sum = 0;

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < N; i++)
  {
    if (a[i] > 50)
      break;
    sum += a[i];
  }

  printf("%d\n", sum);
  return 0;
}
