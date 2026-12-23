#include <stdio.h>

#define N 5000
#define BINS 2048

int main(void)
{
  int data[N];
  int hist[BINS] = {0};
  int bin = 0;

  for (int i = 0; i < N; i++)
  {
    data[i] = (i * 7 + 3) % BINS;
  }

  for (int i = 0; i < N; i++)
  {
    bin = data[i];
    hist[bin] += 1;
  }

  long total = 0;
  for (int b = 0; b < BINS; b++)
  {
    total += hist[b];
  }
  printf("%ld\n", total);
  return 0;
}
