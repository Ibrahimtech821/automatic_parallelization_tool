#include <stdio.h>

#define N 100

int global_count = 0;

int main(void)
{
  int a[N];

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < N; i++)
  {
    global_count += a[i];
  }

  printf("%d\n", global_count);
  return 0;
}
