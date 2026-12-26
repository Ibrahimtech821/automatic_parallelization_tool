#include <stdio.h>
int main(void) {
    int b[100];
    int x = 0;
    int i, j;
    for (i = 0; i < 100; i++) {
        b[i] = x;
        x = x + 1;
    }
    for (j = 0; j < 100; j++)
        printf("%d\n", b[j]);
    return 0;
}