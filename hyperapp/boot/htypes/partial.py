from . import (
    builtin_record,
    TList,
    ref_t,
    tString,
    )


partial_param_t = builtin_record('partial_param', {
    'name': tString,
    'value': ref_t,
    })

partial_param_def_t = builtin_record('partial_param_def', {
    'name': tString,
    'value': tString,
    })


partial_t = builtin_record('partial', {
    'function': ref_t,
    'params': TList(partial_param_t),
    })

partial_def_t = builtin_record('partial_def', {
    'function': tString,
    'params': TList(partial_param_def_t),
    })
