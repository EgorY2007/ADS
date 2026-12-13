def floyd(graph, n):
    dist = [[float('inf')] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            dist[i][j] = graph[i][j]
                
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if dist[i][k] == 1 and dist[k][j] == 1:
                    dist[i][j] = 1
    return dist
    
n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]

dist = floyd(a,n)

for i in range(n):
    print(*dist[i])
