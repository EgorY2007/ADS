def dfs(x):
    visit[x] = 1
    for v in range(n):
        if a[x][v] == 1:
            if visit[v] == 1:
                return True
            if visit[v] == 0 and dfs(v):
                return True
    visit[x] = 2
    return False
    
n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]

visit = [0] * n
for i in range(n):
    if visit[i] == 0:
        if dfs(i):
            print(1)
            break
else:
    print(0)
    
