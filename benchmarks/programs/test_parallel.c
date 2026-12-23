#include <stdio.h>
#include <math.h>
#include <omp.h>

#define N 200000
#define STEPS 100

int main(void)
{
  double values[N];

  #pragma omp parallel for
  for (int i = 0; i < N; i++)
  {
    double value = (i + 1) * 0.00001;

    for (int j = 0; j < STEPS; j++)
    {
      value = sin(value) + sqrt(value + 1.0);
    }

    values[i] = value;
  }

  double checksum = 0.0;

  #pragma omp parallel for reduction(+:checksum)
  for (int i = 0; i < N; i++)
  {
    checksum += values[i];
  }

  printf("%.12f\n", checksum);

  return 0;
}