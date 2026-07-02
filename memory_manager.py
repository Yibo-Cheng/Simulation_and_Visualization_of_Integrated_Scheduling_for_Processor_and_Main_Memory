"""
memory_manager.py

本模块实现“可变分区主存管理”。
它负责四件事：
1. 维护内存分区表；
2. 按不同算法为进程分配内存；
3. 进程完成或撤销时回收内存；
4. 回收后合并相邻空闲分区，减少外部碎片。
"""

from typing import List, Optional

from models import MemoryBlock


class MemoryManager:
    """
    可变分区内存管理器。

    这个类模拟操作系统中的主存分配与回收。
    在可变分区管理方式中，主存不会被提前切成固定大小的块，
    而是根据进程实际需要的大小动态划分。

    例如，系统总内存是 640KB：

    初始状态：
    [ 空闲 640KB ]

    P1 申请 120KB 后：
    [ P1占用 120KB ][ 空闲 520KB ]

    P2 再申请 180KB 后：
    [ P1占用 120KB ][ P2占用 180KB ][ 空闲 340KB ]

    P1 结束释放后：
    [ 空闲 120KB ][ P2占用 180KB ][ 空闲 340KB ]

    本类就是通过维护 blocks 分区表来模拟这种变化。

    主要变量解释表：

    | 变量名 | 类型 | 含义 |
    | --- | --- | --- |
    | self.total_size | int | 主存总大小，默认 640KB |
    | self.blocks | List[MemoryBlock] | 当前内存分区表，按地址从低到高排列 |
    | self.next_fit_index | int | 下次适应算法的查找起点 |

    主要方法：

    | 方法名 | 作用 |
    | --- | --- |
    | allocate() | 为进程分配内存 |
    | free() | 释放进程占用的内存 |
    | utilization() | 计算当前内存利用率 |
    | snapshot() | 返回当前分区表快照 |
    | _first_fit() | 首次适应算法 |
    | _next_fit() | 下次适应算法 |
    | _best_fit() | 最优适应算法 |
    | _worst_fit() | 最坏适应算法 |
    | _merge_free_blocks() | 合并相邻空闲分区 |
    """

    def __init__(self, total_size: int = 640) -> None:
        """
        初始化内存管理器。

        total_size 表示模拟主存的总大小，单位是 KB。
        刚开始时，没有任何进程占用内存，所以整个主存就是一个大的空闲分区。
        """

        # 主存总大小，默认 640KB。课程设计中可以根据测试需要修改这个值。
        self.total_size = total_size

        # 内存分区表。
        # 每一个 MemoryBlock 表示一段连续内存。
        # 初始时只有一个分区：从 0 开始，大小为 total_size，pid=None 表示空闲。
        self.blocks: List[MemoryBlock] = [MemoryBlock(start=0, size=total_size)]

        # 下次适应算法需要记住“上一次从哪里分配”。
        # 下次查找时不再从头开始，而是从这个位置继续向后找。
        self.next_fit_index = 0

    def allocate(self, pid: str, size: int, algorithm: str) -> Optional[int]:
        """
        按指定算法为进程分配内存。

        分配成功返回起始地址；分配失败返回 None。

        参数说明：
        - pid：申请内存的进程编号；
        - size：进程需要的内存大小；
        - algorithm：使用哪一种分配算法。

        分配过程分为三步：
        1. 先调用 _find_block_index() 找到合适的空闲分区；
        2. 如果找不到，说明内存不足，返回 None；
        3. 如果找到了，根据空闲分区大小决定“整块分配”还是“拆分分配”。
        """

        # 第一步：根据算法找到一个能容纳 size 的空闲分区下标。
        index = self._find_block_index(size, algorithm)#输入当前进程size和进程分配算法，获得当前的空闲分区
        if index is None:
            # 没有任何空闲分区能满足需求，分配失败。
            return None

        block = self.blocks[index]
        start_address = block.start

        if block.size == size:
            # 空闲分区刚好等于进程需求，直接标记为已分配。
            block.pid = pid
        else:
            # 空闲分区比进程需求大，需要拆成“已分配分区 + 剩余空闲分区”。
            #
            # 例：
            # 原来：[ 空闲 520KB ]
            # P2 申请 180KB 后：
            #      [ P2占用 180KB ][ 空闲 340KB ]
            allocated = MemoryBlock(start=block.start, size=size, pid=pid)
            free = MemoryBlock(start=block.start + size, size=block.size - size)
            self.blocks[index : index + 1] = [allocated, free]

        if algorithm == "next_fit":
            # 下次适应算法要记录这次分配的位置，下次从这里附近继续查找。
            self.next_fit_index = index

        return start_address

    def free(self, pid: str) -> bool:
        """
        释放某个进程占用的内存。

        释放成功返回 True；如果没有找到该进程的分区，返回 False。

        释放过程：
        1. 在分区表中找到 pid 对应的分区；
        2. 把该分区 pid 改成 None，表示空闲；
        3. 调用 _merge_free_blocks() 合并相邻空闲分区。
        """

        for block in self.blocks:
            if block.pid == pid:
                # pid 设为 None 表示该分区不再属于任何进程，变为空闲分区。
                block.pid = None

                # 释放后可能出现相邻空闲区，需要合并，减少外部碎片。
                self._merge_free_blocks()
                return True
        return False

    def utilization(self) -> float:
        """
        计算当前内存利用率。

        内存利用率 = 已分配内存大小 / 主存总大小。
        """

        used = sum(block.size for block in self.blocks if not block.is_free)
        return used / self.total_size if self.total_size else 0.0

    def snapshot(self) -> List[MemoryBlock]:
        """
        返回分区表快照，供输出时使用。

        这里返回的是新的 MemoryBlock 列表，而不是直接返回 self.blocks。
        这样外部打印或查看分区表时，不会误修改内存管理器内部状态。
        """

        return [MemoryBlock(block.start, block.size, block.pid) for block in self.blocks]

    def _find_block_index(self, size: int, algorithm: str) -> Optional[int]:
        """
        根据算法选择一个可以容纳进程的空闲分区。

        这个方法相当于一个“分发器”：
        它不自己查找分区，而是根据 algorithm 调用对应的算法函数。
        """

        if algorithm == "first_fit":
            return self._first_fit(size)
        if algorithm == "next_fit":
            return self._next_fit(size)
        if algorithm == "best_fit":
            return self._best_fit(size)
        if algorithm == "worst_fit":
            return self._worst_fit(size)
        raise ValueError(f"未知内存分配算法：{algorithm}")

    def _first_fit(self, size: int) -> Optional[int]:
        """
        首次适应算法 First Fit。

        查找规则：
        从低地址到高地址顺序扫描分区表，
        找到第一个“空闲且大小足够”的分区就使用。

        优点：实现简单，查找速度通常较快。
        缺点：低地址区域容易形成较多碎片。
        """

        for index, block in enumerate(self.blocks):
            # block.is_free 表示该分区空闲；block.size >= size 表示能放下进程。
            if block.is_free and block.size >= size:
                return index
        return None

    def _next_fit(self, size: int) -> Optional[int]:
        """
        下次适应算法 Next Fit。

        查找规则：
        不再每次都从分区表开头扫描，而是从上一次分配位置继续向后找。
        如果扫描到末尾还没找到，就回到开头继续找。

        优点：避免每次都集中使用低地址区域。
        缺点：可能错过前面已经释放出来的合适分区。
        """

        count = len(self.blocks)
        for offset in range(count):
            # 使用取模运算实现“扫描到末尾后从头继续”。
            index = (self.next_fit_index + offset) % count
            block = self.blocks[index]
            if block.is_free and block.size >= size:
                return index
        return None

    def _best_fit(self, size: int) -> Optional[int]:
        """
        最优适应算法 Best Fit。

        查找规则：
        先找出所有能容纳进程的空闲分区，
        再选择其中 size 最小的那个，也就是分配后剩余空间最少的分区。

        优点：单次分配看起来最节省空间。
        缺点：容易产生很多很小、难以继续利用的外部碎片。
        """

        # candidates 中保存所有候选分区：(分区下标, 分区大小)。
        candidates = [
            (index, block.size)
            for index, block in enumerate(self.blocks)
            if block.is_free and block.size >= size
        ]
        if not candidates:
            return None
        # 选择候选分区中 size 最小的那个。
        return min(candidates, key=lambda item: item[1])[0]

    def _worst_fit(self, size: int) -> Optional[int]:
        """
        最坏适应算法 Worst Fit。

        查找规则：
        先找出所有能容纳进程的空闲分区，
        再选择其中 size 最大的那个。

        优点：分配后剩下的空闲区仍然比较大，可能还能继续使用。
        缺点：大的空闲分区会被较快消耗。
        """

        # candidates 中保存所有候选分区：(分区下标, 分区大小)。
        candidates = [
            (index, block.size)
            for index, block in enumerate(self.blocks)
            if block.is_free and block.size >= size
        ]
        if not candidates:
            return None
        # 选择候选分区中 size 最大的那个。
        return max(candidates, key=lambda item: item[1])[0]

    def _merge_free_blocks(self) -> None:
        """
        合并相邻空闲分区，模拟可变分区回收后的整理过程。

        为什么要合并？
        如果两个空闲分区在地址上相邻，它们本质上就是一整块连续空闲内存。
        不合并会导致分区表越来越碎，影响后续大进程的分配。

        例：
        [ 空闲 120KB ][ 空闲 180KB ][ P3占用 90KB ]

        合并后：
        [ 空闲 300KB ][ P3占用 90KB ]
        """

        merged: List[MemoryBlock] = []
        for block in self.blocks:
            if merged and merged[-1].is_free and block.is_free:
                # 当前分区和 merged 最后一个分区都空闲，说明二者相邻且可以合并。
                merged[-1].size += block.size
            else:
                # 不能合并时，直接把当前分区加入新的分区表。
                merged.append(block)
        self.blocks = merged
