#include <stdio.h>

#define N 1000

int main(void)
{
  int a[N], b[N];
  int offset = 10;

  for (int i = 0; i < N; i++)
  {
    a[i] = i;
  }

  for (int i = 0; i < N; i++)
  {
    int local = offset;
    offset = local + 5;
    b[i] = a[i] + offset;
    offset = local;
  }

  long sum = 0;
  for (int i = 0; i < N; i++)
  {
    sum += b[i];
  }

  printf("%ld\n", sum);
  return 0;
}
