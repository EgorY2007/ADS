n = int(input())
a = [[int(i) for i in input().split()]for i in range(n)]

istok_otv = []
stok_otv = []
for i in range(len(a)):
    stok = sum(a[i])
    istok = 0
    for j in range(len(a)):
        istok += a[j][i]
    if istok == 0:
        istok_otv.append(i+1)
    if stok == 0:
        stok_otv.append(i+1)
        
print(len(istok_otv))
for i in istok_otv:
    print(i)
print(len(stok_otv))
for i in stok_otv:
    print(i)
            
