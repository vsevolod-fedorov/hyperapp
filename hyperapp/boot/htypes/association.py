from . import (
    builtin_record,
    TList,
    tString,
    ref_t,
    )


association_t = builtin_record('association', {
    'bases': TList(ref_t),
    'service_name': tString,
    'cfg_item': ref_t,
    })
