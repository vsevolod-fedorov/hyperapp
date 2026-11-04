from .code.base.mark import mark


@mark.test.wrapper
def value():
    return 42


assert value() == 42
value.exercise_job_services()
raise RuntimeError('expected failure')
