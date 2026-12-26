#include <stdio.h>

#define N 100

int main(void)
{
  int b[N];
  int x = 0;

  for (int i = 0; i < N; i++)
  {
    if (i == 0)
    {
      x = 5;
    }
    else
    {
      b[i] = x;
    }
  }

  printf("%d\n", b[N - 1]);
  return 0;
}
