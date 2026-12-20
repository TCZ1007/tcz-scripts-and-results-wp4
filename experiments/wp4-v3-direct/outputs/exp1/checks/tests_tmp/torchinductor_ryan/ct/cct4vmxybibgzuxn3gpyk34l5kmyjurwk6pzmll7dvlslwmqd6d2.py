
from ctypes import c_void_p, c_long
import torch
import math
import random
import os
import tempfile
from math import inf, nan
from torch._inductor.hooks import run_intermediate_hooks
from torch._inductor.utils import maybe_profile

from torch import empty_strided, device
from torch._inductor.codecache import AsyncCompile
from torch._inductor.select_algorithm import extern_kernels

aten = torch.ops.aten
assert_size_stride = torch._C._dynamo.guards.assert_size_stride
reinterpret_tensor = torch.ops.inductor._reinterpret_tensor
async_compile = AsyncCompile()
constant0 = None  # 5855f9030abd9655e72fdfeffbfad59bc94f1eadcdaba787214e4cd156463947


cpp_fused_lift_fresh_mul_0 = async_compile.cpp('''
#include "/home/ryan/ws/vamr/wp4v3/outputs/exp1/checks/tests_tmp/torchinductor_ryan/ib/cibrnuq56cxamjj4krp4zpjvsirbmlolpbnmomodzyd46huzhdw7.h"
extern "C" void kernel(const double* in_ptr0,
                       const double* in_ptr1,
                       double* out_ptr0)
{
    {
        #pragma GCC ivdep
        for(long i0=static_cast<long>(0L); i0<static_cast<long>(3L); i0+=static_cast<long>(1L))
        {
            #pragma GCC ivdep
            for(long i1=static_cast<long>(0L); i1<static_cast<long>(3L); i1+=static_cast<long>(1L))
            {
                auto tmp0 = in_ptr0[static_cast<long>(i1 + (4L*i0))];
                auto tmp1 = in_ptr1[static_cast<long>(i1)];
                auto tmp2 = decltype(tmp0)(tmp0 * tmp1);
                out_ptr0[static_cast<long>(i1 + (3L*i0))] = tmp2;
            }
        }
    }
}
''')


cpp_fused_copy_fill_neg_select_scatter_slice_slice_scatter_zeros_1 = async_compile.cpp('''
#include "/home/ryan/ws/vamr/wp4v3/outputs/exp1/checks/tests_tmp/torchinductor_ryan/ib/cibrnuq56cxamjj4krp4zpjvsirbmlolpbnmomodzyd46huzhdw7.h"
extern "C" void kernel(const double* in_ptr0,
                       const double* in_ptr1,
                       double* out_ptr0,
                       double* out_ptr1)
{
    {
        #pragma GCC ivdep
        for(long i0=static_cast<long>(0L); i0<static_cast<long>(4L); i0+=static_cast<long>(1L))
        {
            #pragma GCC ivdep
            for(long i1=static_cast<long>(0L); i1<static_cast<long>(4L); i1+=static_cast<long>(1L))
            {
                auto tmp0 = static_cast<long>(i1);
                auto tmp1 = static_cast<long>(3);
                auto tmp2 = tmp0 < tmp1;
                auto tmp3 = [&]
                {
                    auto tmp4 = static_cast<long>(i0);
                    auto tmp5 = static_cast<long>(3);
                    auto tmp6 = tmp4 >= tmp5;
                    auto tmp7 = [&]
                    {
                        auto tmp8 = in_ptr0[static_cast<long>(i1)];
                        auto tmp9 = decltype(tmp8)(-tmp8);
                        return tmp9;
                    }
                    ;
                    auto tmp10 = tmp6 ? tmp7() : static_cast<decltype(tmp7())>(0.0);
                    auto tmp11 = static_cast<long>(i1);
                    auto tmp12 = tmp11 < tmp5;
                    auto tmp13 = [&]
                    {
                        auto tmp14 = static_cast<long>(i0);
                        auto tmp15 = static_cast<long>(3);
                        auto tmp16 = tmp14 < tmp15;
                        auto tmp17 = [&]
                        {
                            auto tmp18 = in_ptr1[static_cast<long>(i1 + (3L*i0))];
                            return tmp18;
                        }
                        ;
                        auto tmp19 = tmp16 ? tmp17() : static_cast<decltype(tmp17())>(0.0);
                        auto tmp20 = static_cast<int>(i1);
                        auto tmp21 = static_cast<int>(3);
                        auto tmp22 = tmp20 == tmp21;
                        auto tmp23 = static_cast<int>(i0);
                        auto tmp24 = tmp23 == tmp21;
                        auto tmp25 = static_cast<double>(1.0);
                        auto tmp26 = static_cast<double>(0.0);
                        auto tmp27 = tmp24 ? tmp25 : tmp26;
                        auto tmp28 = tmp22 ? tmp27 : tmp26;
                        auto tmp29 = tmp16 ? tmp19 : tmp28;
                        return tmp29;
                    }
                    ;
                    auto tmp30 = tmp12 ? tmp13() : static_cast<decltype(tmp13())>(0.0);
                    auto tmp31 = static_cast<int>(i1);
                    auto tmp32 = static_cast<int>(3);
                    auto tmp33 = tmp31 == tmp32;
                    auto tmp34 = static_cast<int>(i0);
                    auto tmp35 = tmp34 == tmp32;
                    auto tmp36 = static_cast<double>(1.0);
                    auto tmp37 = static_cast<double>(0.0);
                    auto tmp38 = tmp35 ? tmp36 : tmp37;
                    auto tmp39 = tmp33 ? tmp38 : tmp37;
                    auto tmp40 = tmp12 ? tmp30 : tmp39;
                    auto tmp41 = tmp6 ? tmp10 : tmp40;
                    return tmp41;
                }
                ;
                auto tmp42 = tmp2 ? tmp3() : static_cast<decltype(tmp3())>(0.0);
                auto tmp43 = [&]
                {
                    auto tmp44 = static_cast<long>(i0);
                    auto tmp45 = static_cast<long>(3);
                    auto tmp46 = tmp44 < tmp45;
                    auto tmp47 = [&]
                    {
                        auto tmp48 = in_ptr1[static_cast<long>(i1 + (3L*i0))];
                        return tmp48;
                    }
                    ;
                    auto tmp49 = tmp46 ? tmp47() : static_cast<decltype(tmp47())>(0.0);
                    auto tmp50 = static_cast<int>(i1);
                    auto tmp51 = static_cast<int>(3);
                    auto tmp52 = tmp50 == tmp51;
                    auto tmp53 = static_cast<int>(i0);
                    auto tmp54 = tmp53 == tmp51;
                    auto tmp55 = static_cast<double>(1.0);
                    auto tmp56 = static_cast<double>(0.0);
                    auto tmp57 = tmp54 ? tmp55 : tmp56;
                    auto tmp58 = tmp52 ? tmp57 : tmp56;
                    auto tmp59 = tmp46 ? tmp49 : tmp58;
                    return tmp59;
                }
                ;
                auto tmp60 = tmp2 ? tmp43() : static_cast<decltype(tmp43())>(0.0);
                auto tmp61 = static_cast<int>(i1);
                auto tmp62 = static_cast<int>(3);
                auto tmp63 = tmp61 == tmp62;
                auto tmp64 = static_cast<int>(i0);
                auto tmp65 = tmp64 == tmp62;
                auto tmp66 = static_cast<double>(1.0);
                auto tmp67 = static_cast<double>(0.0);
                auto tmp68 = tmp65 ? tmp66 : tmp67;
                auto tmp69 = tmp63 ? tmp68 : tmp67;
                auto tmp70 = tmp2 ? tmp60 : tmp69;
                auto tmp71 = tmp2 ? tmp42 : tmp70;
                out_ptr0[static_cast<long>(i1 + (4L*i0))] = tmp71;
            }
        }
    }
    {
        #pragma GCC ivdep
        for(long i0=static_cast<long>(0L); i0<static_cast<long>(4L); i0+=static_cast<long>(1L))
        {
            #pragma GCC ivdep
            for(long i1=static_cast<long>(0L); i1<static_cast<long>(4L); i1+=static_cast<long>(1L))
            {
                auto tmp0 = out_ptr0[static_cast<long>(i0 + (4L*i1))];
                out_ptr1[static_cast<long>(i1 + (4L*i0))] = tmp0;
            }
        }
    }
}
''')


async_compile.wait(globals())
del async_compile

def call(args):
    arg0_1, = args
    args.clear()
    assert_size_stride(arg0_1, (1, 3, 4), (12, 4, 1))
    buf0 = empty_strided((1, 3, 3), (9, 3, 1), device='cpu', dtype=torch.float64)
    cpp_fused_lift_fresh_mul_0(c_void_p(arg0_1.data_ptr()), c_void_p(constant0.data_ptr()), c_void_p(buf0.data_ptr()))
    buf1 = empty_strided((1, 3, 1), (3, 1, 1), device='cpu', dtype=torch.float64)
    # Source Nodes: [bmm], Original ATen: [aten.bmm]
    extern_kernels.bmm(reinterpret_tensor(buf0, (1, 3, 3), (0, 1, 3), 0), reinterpret_tensor(arg0_1, (1, 3, 1), (12, 4, 1), 3), out=buf1)
    del arg0_1
    buf2 = empty_strided((1, 4, 4), (16, 1, 4), device='cpu', dtype=torch.float64)
    buf3 = empty_strided((1, 4, 4), (16, 4, 1), device='cpu', dtype=torch.float64)
    cpp_fused_copy_fill_neg_select_scatter_slice_slice_scatter_zeros_1(c_void_p(buf1.data_ptr()), c_void_p(buf0.data_ptr()), c_void_p(buf2.data_ptr()), c_void_p(buf3.data_ptr()))
    return (buf3, )


def benchmark_compiled_module(times=10, repeat=10):
    from torch._dynamo.testing import rand_strided
    from torch._inductor.utils import print_performance
    global constant0
    constant0 = rand_strided((1, 1, 3), (3, 3, 1), device='cpu', dtype=torch.float64)
    arg0_1 = rand_strided((1, 3, 4), (12, 4, 1), device='cpu', dtype=torch.float64)
    return print_performance(lambda: call([arg0_1]), times=times, repeat=repeat)


if __name__ == "__main__":
    from torch._inductor.wrapper_benchmark import compiled_module_main
    compiled_module_main('None', benchmark_compiled_module)
