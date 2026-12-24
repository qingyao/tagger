// Tagger::load_names must keep different entities of the same name apart, no
// matter where their identifiers are in memory. This test puts two identifiers
// exactly 4 GB apart, so that the lower 32 bits of their addresses are equal.

#include <cstdio>
#include <cstdlib>
#include <new>
#include <string>
#include <sys/mman.h>
#include <unistd.h>

#include "../tagger.h"

static const size_t GAP = size_t(1) << 32;
static const char* const LOW  = "identifier-placed-at-the-low--address";
static const char* const HIGH = "identifier-placed-at-the-high-address";
static const size_t PLACED_SIZE = 38;  // both identifiers with their final zero

static char* region = NULL;
static int placed = 0;

static bool in_region(void* p)
{
	return region != NULL && (char*)p >= region && (char*)p < region+GAP+4096;
}

void* operator new(size_t size)
{
	void* p = malloc(size);
	if (p == NULL) {
		throw std::bad_alloc();
	}
	return p;
}

void* operator new[](size_t size)
{
	if (region != NULL && size == PLACED_SIZE && placed < 2) {
		return region+GAP*placed++;
	}
	return operator new(size);
}

void operator delete(void* p) noexcept
{
	if (!in_region(p)) {
		free(p);
	}
}

void operator delete[](void* p) noexcept
{
	operator delete(p);
}

static string write_file(const char* text)
{
	char filename[] = "/tmp/test_load_names_XXXXXX";
	int file = mkstemp(filename);
	if (file < 0 || write(file, text, strlen(text)) != (ssize_t)strlen(text)) {
		perror(filename);
		exit(2);
	}
	close(file);
	return filename;
}

static int failures = 0;

static void check(bool ok, const char* what)
{
	printf("%s: %s\n", ok ? "ok" : "FAILED", what);
	failures += !ok;
}

int main()
{
	string entities_file = write_file((string("1\t9606\t")+LOW+"\n2\t-23\t"+HIGH+"\n").c_str());
	string names_file = write_file("1\tMSRA\n2\tMsrA\n2\tmsrA\n");  // entity 2 is listed twice

	Tagger with_serials(true);
	with_serials.load_names(entities_file.c_str(), names_file.c_str());
	check(with_serials.resolve_name("MSRA").size() == 2, "serials: both entities are kept, each once");

	region = (char*)mmap(NULL, GAP+4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
	if (region == MAP_FAILED) {
		perror("mmap");
		return 2;
	}
	Tagger with_strings(false);
	with_strings.load_names(entities_file.c_str(), names_file.c_str());
	check(placed == 2 && strcmp(region, LOW) == 0 && strcmp(region+GAP, HIGH) == 0, "the identifiers are exactly 4 GB apart");
	Entities found = with_strings.resolve_name("MSRA");
	check(found.size() == 2, "identifiers: both entities are kept, each once");
	check(found.size() == 2 && strcmp(found[0].id.string, LOW) == 0 && strcmp(found[1].id.string, HIGH) == 0, "identifiers: they are the right ones");

	unlink(entities_file.c_str());
	unlink(names_file.c_str());
	printf(failures ? "FAILED\n" : "OK\n");
	fflush(stdout);
	_exit(failures > 0);
}
