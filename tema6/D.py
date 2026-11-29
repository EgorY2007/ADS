def dfs(x):
    visit[x] = True
    for v in range(n):
        if a[x][v] == 1 and not visit[v]:
            dfs(v)

n, s = map(int, input().split())
a = [[int(i) for i in input().split()]for i in range(n)]
visit = [False] * n

dfs(s-1)
print(sum(visit))
    
