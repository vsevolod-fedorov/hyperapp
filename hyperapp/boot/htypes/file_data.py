from . import (
    builtin_record,
    tString,
    tBinary,
    )


file_data_t = builtin_record('file_data', {
    'data': tBinary,
    })


file_data_def_t = builtin_record('file_data_def', {
    'file_name': tString,
    })
