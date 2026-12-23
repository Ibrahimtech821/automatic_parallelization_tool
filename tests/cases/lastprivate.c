#include <stdio.h>

#define N 1000

int main(void)
{
  int a[N];
  int last_val = 0;

  for (int i = 0; i < N; i++)
  {
    a[i] = i * 3 + 1;
  }

  for (int i = 0; i < N; i++)
  {
    last_val = a[i];
  }

  printf("%d\n", last_val);
  return 0;
}
