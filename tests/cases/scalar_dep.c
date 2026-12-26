#include <stdio.h>

#define N 100

int main(void)
{
  int b[N];
  int x = 0;

  for (int i = 0; i < N; i++)
  {
    b[i] = x;
    x = x + 1;
  }

  long sum = 0;
  for (int i = 0; i < N; i++)
  {
    sum += b[i];
  }

  printf("%ld\n", sum);
  return 0;
}
