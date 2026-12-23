#include <stdio.h>

#define N 100

int main(void)
{
  int a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < N; i++)
  {
    if (a[i] == 42)
      return 0;
  }

  printf("not found\n");
  return 0;
}
