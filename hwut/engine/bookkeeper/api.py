"""SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
______________________________________________________________________________

PURPOSE: THE ONE DOOR into 'engine/bookkeeper'. Everything outside the
         component reaches it through this module and through no other.

WHAT A CALLER IS TOLD TO BUILD -- the configurations, and they stand
here because A CONFIGURATION CONFIGURES A COMPONENT AND THEREFORE
BELONGS ON ITS DOOR:

    StoreConfig         what a store is told: where it writes and
                        under what naming
    NamingConfig        how a record is named from test and choice
    STAIN_STDERR_WORD   the stain keyword of a test that spoke on
                        stderr untolerated (services E-136)
    E_TestVerdict       what the book says of a choice's standing:
                        pass, fail, aspirant (B-14)
    CAPS_FIELD_DB       the author's caps vocabulary against the
                        procsitter's field names -- one list, read by
                        the adapter and by the book

WHAT A CALLER ASKS:

    Bookkeeper          the book AND the register of one directory:
                        what was decided, and the ids issued once --
                        written by it alone, each act under the
                        directory's lock; 'held()' for a session (B-9)
    Store               the records of one directory: what was written
    DirectoryLock, DirectoryBusy
                        the store's access check, and its refusal
    TestIdDb, TestIdFault
                        the register's READ-ONLY snapshot type (a
                        gather parses one from text); the fault
    TestRunId, run_id_of_text
                        the identity of one run
    ObservationDb, Observation, ObservationFault, observation_of
                        THIS MACHINE'S local observations -- the other
                        half of a record, and not the book (E-22)
    STORE_DIRECTORY_NAME, BOOK_FORBIDDEN_IN_NAME
    GOOD_OWNED_FILE_TUPLE
                        the bookkeeper's own files under GOOD/ (book,
                        legacy book, register): a walker of GOOD/ for
                        oracles skips these, asked here, never listed
                        what a test or choice name may not carry, so
                        the book's table survives it: the enforcer
                        asks, and adapts when this changes
                        the two names a caller must spell the same way
                        the component does
    GroupTable, GroupDb, parse_group_table, GroupFault
                        the group table a directory states, and the
                        fault where it does not hold
    source_digest_of    the digest that says whether a source moved
    LOCK_DIRECTORY_NAME the lock's place under 'TMP/'
    RunIdFault          a run id that does not read
    IdScope, ID_LIMIT   one id scope: the allocation law every numbered
                        thing shares, and its ceiling
    decimal_text, decimal_parts, number_of_decimal, id_text, id_number,
    DIGITS, BASE        the spellings of an id: decimal, and base 64 at
                        one width

TWO DATABASES, ONE DOOR. The book holds DECISIONS and the observation
database holds WHAT THIS MACHINE SAW (E-36); they are different files,
different lifetimes and different questions, but one component owns
both, and a caller that has one usually wants the other in the same
breath.

IT HOLDS NOTHING OF ITS OWN -- imports and '__all__'.

SUBSTITUTE AT THE DOOR. A re-export binds its names once, at import.
A test replacing a class must replace it here, since this is what the
product reads.

THE RULE IS EXECUTABLE: 'adm/LAYERING.txt' names this module in a
'DOOR' line. The component's own suites are inside the wall.
______________________________________________________________________________
"""
from .bookkeeper    import (Bookkeeper, BOOK_FORBIDDEN_IN_NAME,
                            GOOD_OWNED_FILE_TUPLE, NOMINAL_SUFFIX_DB,
                            STORE_DIRECTORY_NAME, SUBJECT_BY_SUFFIX_DB,
                            SIDECAR_SUFFIX_TUPLE, compare_setup_delta,
                            error_witness_name, key_parts_of,
                            file_row_split, RegisterFault,
                            nominal_stands_f, STAIN_CONSTRAINT_WORD,
                            BOOK_DIRECTORY_NAME, book_path_of,
                            standing_book_path,
                            STAIN_STDERR_WORD,
                            stain_text, unstable_f)
from .configuration import (CAPS_FIELD_DB, E_TestVerdict,
                            NamingConfig, StoreConfig)
from .good_link     import (LINK_SUFFIX, LinkFault, NominalLinked,
                            boundary_fault,
                            link_path_of, link_target, link_tuple,
                            links_to, nominal_resolved, root_of,
                            text_path_of, write_link)
from .group_table   import (EMPTY_GROUP, GroupDb, GroupFault,
                            GroupTable, parse_group_table)
from .id_scope      import (BASE, DIGITS, ID_LIMIT, IdScope,
                            decimal_parts, decimal_text, id_number,
                            id_text, number_of_decimal)
from .observation   import (Observation, ObservationDb, ObservationFault,
                            observation_of)
from .stream_store  import (DirectoryBusy, DirectoryLock,
                            LOCK_DIRECTORY_NAME, Store,
                            source_digest_of)
from .revision_record import (VERDICT_FILE_NAME,
                              dir_name_of as record_dir_name_of,
                              read as record_read)
from .test_id_db    import TestIdDb, TestIdFault
from .test_run_id   import RunIdFault, TestRunId, run_id_of_text
from .test_run_info.of_disk import (carries_unaccepted_f,
                                    carries_unaccepted_text_f)

__all__ = ("BASE", "DIGITS", "ID_LIMIT", "IdScope", "decimal_parts",
           "decimal_text", "id_number", "id_text", "number_of_decimal",
           "Bookkeeper", "CAPS_FIELD_DB", "DirectoryBusy",
           "DirectoryLock", "E_TestVerdict", "EMPTY_GROUP", "GroupDb", "GroupFault", "GroupTable", "BOOK_FORBIDDEN_IN_NAME", "GOOD_OWNED_FILE_TUPLE", "LOCK_DIRECTORY_NAME",
           "NOMINAL_SUFFIX_DB", "NamingConfig", "Observation",
           "ObservationDb", "ObservationFault", "RunIdFault",
           "STORE_DIRECTORY_NAME", "SUBJECT_BY_SUFFIX_DB",
           "Store", "StoreConfig", "TestIdDb", "TestIdFault",
           "SIDECAR_SUFFIX_TUPLE", "TestRunId", "carries_unaccepted_f",
           "carries_unaccepted_text_f",
           "compare_setup_delta",
           "error_witness_name", "key_parts_of", "file_row_split", "RegisterFault",
           "nominal_stands_f",
           "BOOK_DIRECTORY_NAME", "book_path_of", "standing_book_path",
           "VERDICT_FILE_NAME", "record_dir_name_of", "record_read",
           "observation_of", "STAIN_CONSTRAINT_WORD", "STAIN_STDERR_WORD",
           "stain_text",
           "LINK_SUFFIX", "LinkFault", "NominalLinked", "boundary_fault", "link_path_of",
           "link_target", "link_tuple", "links_to", "nominal_resolved",
           "root_of", "text_path_of", "write_link",
           "unstable_f",
           "parse_group_table", "run_id_of_text", "source_digest_of")
