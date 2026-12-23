#include <stdio.h>

#define N 5000
#define BINS 2048

static int data[N];
static long hist[BINS];

int main(void)
{
  for (int i = 0; i < N; i++)
    data[i] = (i * 7 + 3) % BINS;

  for (int i = 0; i < N; i++)
    hist[data[i] % BINS]++;

  long total = 0;
  for (int b = 0; b < BINS; b++)
    total += hist[b];

  printf("%ld\n", total);
  return 0;
}
