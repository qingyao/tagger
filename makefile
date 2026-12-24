CC     = g++
CFLAGS = -fpic -Wall -O3 -std=c++11
LFLAGS = -fpic -shared -lboost_regex

# Python versions to build the interface for. Both can be built in the same
# folder: Python 3 loads the file with its version in the name, Python 2 loads
# _tagger_swig.so.
PYTHON3 = python3
PYTHON2 = /opt/python2.7/bin/python2.7

PYTHON3_INCLUDE = $(shell $(PYTHON3) -c "import sysconfig; print(sysconfig.get_path('include'))")
PYTHON3_SUFFIX := $(shell $(PYTHON3) -c "import sysconfig; print(sysconfig.get_config_var('EXT_SUFFIX'))")
PYTHON2_INCLUDE = $(shell $(PYTHON2) -c "import sysconfig; print(sysconfig.get_path('include'))")

all: python3 libtagger.so libtagger.a tagcorpus cleandict environments organisms species

python3: tagger_swig.py _tagger_swig$(PYTHON3_SUFFIX)

python2: tagger_swig.py _tagger_swig.so

.PHONY: all python3 python2 test clean

test: python3 tests/test_load_names
	tests/test_load_names
	$(PYTHON3) tests/test_tagger.py

clean:
	rm -f tagger_swig.py tagcorpus cleandict environments organisms species spring tests/test_load_names *.pyc *_wrap.cxx *.o *.a *.so

#
# Make C-style Python interpreter wrapper C-code layer.
#
tagger_swig.py tagger_swig_wrap.cxx: tagger_swig.i tagger.h
	swig -python -c++ -threads -DSWIG_PYTHON_LEGACY_BOOL $<
	
tagger.o: tagger.cxx acronyms.h tagger.h tagger_types.h tagger_core.h acronyms.h hash.h tokens.h
	$(CC) $(CFLAGS) -c $<

tagger_swig_wrap.py3.o: tagger_swig_wrap.cxx tagger.h tagger_types.h tagger_core.h acronyms.h hash.h tokens.h
	$(CC) $(CFLAGS) -I$(PYTHON3_INCLUDE) -c -o $@ $<

tagger_swig_wrap.py2.o: tagger_swig_wrap.cxx tagger.h tagger_types.h tagger_core.h acronyms.h hash.h tokens.h
	$(CC) $(CFLAGS) -I$(PYTHON2_INCLUDE) -c -o $@ $<

#
# Link to make the Python wrapped C/C++ tagger interface in
# the Shared Object: _tagger_swig.so.
#
_tagger_swig$(PYTHON3_SUFFIX): tagger_swig_wrap.py3.o
	$(CC) -o $@ $< $(LFLAGS)

_tagger_swig.so: tagger_swig_wrap.py2.o
	$(CC) -o $@ $< $(LFLAGS)

#
# Link to make the C/C++ stand-alone Shared Object for
# inclusing the C/C++ tagger in other C++ programs.
#
libtagger.so: tagger.o
	$(CC) -o $@ $< $(LFLAGS)

libtagger.a: tagger.o
	ar -rfs -o $@ $<

tagcorpus: tagcorpus.cxx acronyms.h document.h file.h hash.h mutex.h thread.h match_handlers.h base_handlers.h meta_handlers.h print_handlers.h score_handlers.h segment_handlers.h batch_tagger.h threaded_batch_tagger.h tagger.h tagger_core.h tagger_types.h tightvector.h tokens.h
	$(CC) -o $@ $< $(CFLAGS) -lboost_regex -pthread -lm

cleandict: cleandict.cxx acronyms.h file.h hash.h tagger.h tagger_core.h tagger_types.h
	$(CC) -o $@ $< $(CFLAGS) -lboost_regex -pthread -lm

%: %.cxx acronyms.h document.h file.h hash.h mutex.h match_handlers.h base_handlers.h batch_tagger.h tagger.h tagger_core.h tagger_types.h tightvector.h tokens.h
	$(CC) -o $@ $< $(CFLAGS) -lboost_regex -pthread -lm
