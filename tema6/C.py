n, m = map(int, input().split())
a = [[0 for _ in range(n)] for _ in range(n)]

for _ in range(m):
    edge = list(map(int, input().split()))
    a[edge[0]-1][edge[1]-1] = 1
    a[edge[1]-1][edge[0]-1] = 1

for i in range(n):
    if sum(a[i]) != n-1:
        print('NO')
        exit()
print('YES')




            
