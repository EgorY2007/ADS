def floyd(graph, n):
    dist = [[float('inf')] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            dist[i][j] = graph[i][j]
                
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if dist[i][k] + dist[k][j] < dist[i][j]:
                    dist[i][j] =  dist[i][k] + dist[k][j]
    return dist
    
n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]

dist = floyd(a,n)
for i in range(n):
    if dist[i][i] < 0:
        print(-1)
        exit()

otv = float('inf')
for i in range(n):
    for j in range(n):
        if i != j and dist[i][j] < otv:
            otv = dist[i][j]

print(otv)
