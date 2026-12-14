# Hand-verification step tables

Reference string (Silberschatz, *Operating System Concepts*): `7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1`, 3 frames.

## FIFO: 15 misses, hit ratio 0.25

| step | access | result | evicted | cache after |
|---:|---:|:---:|:---:|:---|
| 1 | 7 | **miss** | - | 7 |
| 2 | 0 | **miss** | - | 7 0 |
| 3 | 1 | **miss** | - | 7 0 1 |
| 4 | 2 | **miss** | 7 | 0 1 2 |
| 5 | 0 | hit | - | 0 1 2 |
| 6 | 3 | **miss** | 0 | 1 2 3 |
| 7 | 0 | **miss** | 1 | 2 3 0 |
| 8 | 4 | **miss** | 2 | 3 0 4 |
| 9 | 2 | **miss** | 3 | 0 4 2 |
| 10 | 3 | **miss** | 0 | 4 2 3 |
| 11 | 0 | **miss** | 4 | 2 3 0 |
| 12 | 3 | hit | - | 2 3 0 |
| 13 | 2 | hit | - | 2 3 0 |
| 14 | 1 | **miss** | 2 | 3 0 1 |
| 15 | 2 | **miss** | 3 | 0 1 2 |
| 16 | 0 | hit | - | 0 1 2 |
| 17 | 1 | hit | - | 0 1 2 |
| 18 | 7 | **miss** | 0 | 1 2 7 |
| 19 | 0 | **miss** | 1 | 2 7 0 |
| 20 | 1 | **miss** | 2 | 7 0 1 |

## LRU: 12 misses, hit ratio 0.40

| step | access | result | evicted | cache after |
|---:|---:|:---:|:---:|:---|
| 1 | 7 | **miss** | - | 7 |
| 2 | 0 | **miss** | - | 7 0 |
| 3 | 1 | **miss** | - | 7 0 1 |
| 4 | 2 | **miss** | 7 | 0 1 2 |
| 5 | 0 | hit | - | 1 2 0 |
| 6 | 3 | **miss** | 1 | 2 0 3 |
| 7 | 0 | hit | - | 2 3 0 |
| 8 | 4 | **miss** | 2 | 3 0 4 |
| 9 | 2 | **miss** | 3 | 0 4 2 |
| 10 | 3 | **miss** | 0 | 4 2 3 |
| 11 | 0 | **miss** | 4 | 2 3 0 |
| 12 | 3 | hit | - | 2 0 3 |
| 13 | 2 | hit | - | 0 3 2 |
| 14 | 1 | **miss** | 0 | 3 2 1 |
| 15 | 2 | hit | - | 3 1 2 |
| 16 | 0 | **miss** | 3 | 1 2 0 |
| 17 | 1 | hit | - | 2 0 1 |
| 18 | 7 | **miss** | 2 | 0 1 7 |
| 19 | 0 | hit | - | 1 7 0 |
| 20 | 1 | hit | - | 7 0 1 |

## OPT: 9 misses, hit ratio 0.55

| step | access | result | evicted | cache after |
|---:|---:|:---:|:---:|:---|
| 1 | 7 | **miss** | - | 7 |
| 2 | 0 | **miss** | - | 0 7 |
| 3 | 1 | **miss** | - | 0 1 7 |
| 4 | 2 | **miss** | 7 | 0 2 1 |
| 5 | 0 | hit | - | 0 2 1 |
| 6 | 3 | **miss** | 1 | 0 2 3 |
| 7 | 0 | hit | - | 2 3 0 |
| 8 | 4 | **miss** | 0 | 2 3 4 |
| 9 | 2 | hit | - | 3 2 4 |
| 10 | 3 | hit | - | 3 2 4 |
| 11 | 0 | **miss** | 4 | 3 2 0 |
| 12 | 3 | hit | - | 2 0 3 |
| 13 | 2 | hit | - | 2 0 3 |
| 14 | 1 | **miss** | 3 | 2 0 1 |
| 15 | 2 | hit | - | 0 1 2 |
| 16 | 0 | hit | - | 1 0 2 |
| 17 | 1 | hit | - | 0 1 2 |
| 18 | 7 | **miss** | 2 | 0 1 7 |
| 19 | 0 | hit | - | 1 0 7 |
| 20 | 1 | hit | - | 0 1 7 |

## Belady's anomaly (FIFO)

String `1 2 3 4 1 2 5 1 2 3 4 5`

### 3 frames: 9 misses

| step | access | result | evicted | cache after |
|---:|---:|:---:|:---:|:---|
| 1 | 1 | **miss** | - | 1 |
| 2 | 2 | **miss** | - | 1 2 |
| 3 | 3 | **miss** | - | 1 2 3 |
| 4 | 4 | **miss** | 1 | 2 3 4 |
| 5 | 1 | **miss** | 2 | 3 4 1 |
| 6 | 2 | **miss** | 3 | 4 1 2 |
| 7 | 5 | **miss** | 4 | 1 2 5 |
| 8 | 1 | hit | - | 1 2 5 |
| 9 | 2 | hit | - | 1 2 5 |
| 10 | 3 | **miss** | 1 | 2 5 3 |
| 11 | 4 | **miss** | 2 | 5 3 4 |
| 12 | 5 | hit | - | 5 3 4 |

### 4 frames: 10 misses

| step | access | result | evicted | cache after |
|---:|---:|:---:|:---:|:---|
| 1 | 1 | **miss** | - | 1 |
| 2 | 2 | **miss** | - | 1 2 |
| 3 | 3 | **miss** | - | 1 2 3 |
| 4 | 4 | **miss** | - | 1 2 3 4 |
| 5 | 1 | hit | - | 1 2 3 4 |
| 6 | 2 | hit | - | 1 2 3 4 |
| 7 | 5 | **miss** | 1 | 2 3 4 5 |
| 8 | 1 | **miss** | 2 | 3 4 5 1 |
| 9 | 2 | **miss** | 3 | 4 5 1 2 |
| 10 | 3 | **miss** | 4 | 5 1 2 3 |
| 11 | 4 | **miss** | 5 | 1 2 3 4 |
| 12 | 5 | **miss** | 1 | 2 3 4 5 |

## ARC, capacity 2: every case of the paper's pseudocode

String `4 3 2 2 4 3 1 4 5 3 2`: 9 misses. T1 = seen once, T2 = seen twice or more, B1/B2 = ghosts (names only) evicted from T1/T2, p = target size of T1. Lists are LRU to MRU.

| step | access | result | evicted | cache after | case | lists after |
|---:|---:|:---:|:---:|:---|:---|:---|
| 1 | 4 | **miss** | - | 4 | IV (cache not full) | T1[4] T2[-] B1[-] B2[-] p=0 |
| 2 | 3 | **miss** | - | 4 3 | IV (cache not full) | T1[4 3] T2[-] B1[-] B2[-] p=0 |
| 3 | 2 | **miss** | 4 | 3 2 | IV.A(ii) | T1[3 2] T2[-] B1[-] B2[-] p=0 |
| 4 | 2 | hit | - | 3 2 | I | T1[3] T2[2] B1[-] B2[-] p=0 |
| 5 | 4 | **miss** | 3 | 4 2 | IV.B(ii) | T1[4] T2[2] B1[3] B2[-] p=0 |
| 6 | 3 | **miss** | 2 | 4 3 | II | T1[4] T2[3] B1[-] B2[2] p=1 |
| 7 | 1 | **miss** | 3 | 4 1 | IV.B(ii) | T1[4 1] T2[-] B1[-] B2[2 3] p=1 |
| 8 | 4 | hit | - | 1 4 | I | T1[1] T2[4] B1[-] B2[2 3] p=1 |
| 9 | 5 | **miss** | 4 | 1 5 | IV.B(i) | T1[1 5] T2[-] B1[-] B2[3 4] p=1 |
| 10 | 3 | **miss** | 1 | 5 3 | III | T1[5] T2[3] B1[1] B2[4] p=0 |
| 11 | 2 | **miss** | 5 | 2 3 | IV.A(i) | T1[2] T2[3] B1[5] B2[4] p=0 |
