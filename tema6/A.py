n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]

for i in range(n):
    if a[i][i] != 0:
        print('NO')
        exit()
    for j in range(i+1, n):
        if a[i][j] != a[j][i]:
            print('NO')
            exit()
print('YES')

    
        
            
