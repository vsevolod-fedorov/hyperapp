from . import (
    builtin_record,
    ref_t,
    tString,
    )


attribute_t = builtin_record('attribute', {
    'object': ref_t,
    'attr_name': tString,
    })

attribute_def_t = builtin_record('attribute_def', {
    'object': tString,
    'attr_name': tString,
    })
