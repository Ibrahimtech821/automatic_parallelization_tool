#include <stdio.h>

#define ROWS 64
#define COLS 64

int main(void)
{
  double a[ROWS][COLS], b[ROWS][COLS], c[ROWS][COLS];

  for (int i = 0; i < ROWS; i++)
  {
    for (int j = 0; j < COLS; j++)
    {
      a[i][j] = i + j * 0.5;
      b[i][j] = i * 0.25 + j;
    }
  }

  for (int i = 0; i < ROWS; i++)
  {
    for (int j = 0; j < COLS; j++)
    {
      c[i][j] = a[i][j] + b[i][j];
    }
  }

  double sum = 0.0;
  for (int i = 0; i < ROWS; i++)
  {
    sum += c[i][i];
  }

  printf("%.4f\n", sum);
  return 0;
}
