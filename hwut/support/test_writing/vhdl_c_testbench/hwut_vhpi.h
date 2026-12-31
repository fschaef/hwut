/* SPDX-License: MIT; Project HWUT; (C) Frank-Rene Schaefer
 * _____________________________________________________________________________
 *
 * PURPOSE: THE PLUMBING OF THE VHPIDIRECT GLUE, for a binding that stands in
 *          a file of its own beside 'hwut_vhpi.c' (so the 'hwucon_vhpi.c' of the package 'hwucon'): how
 *          a VHDL string arrives, how a text goes back, and the table of
 *          handles. 'hwut_vhpi.c' holds all of it and explains it.
 * _____________________________________________________________________________
 */
#ifndef HWUT_VHPI_H
#define HWUT_VHPI_H
#include <stdint.h>

typedef struct { int32_t left, right; int8_t direction; int32_t length; } HwutVhpi_Bounds;
typedef struct { char* base; HwutVhpi_Bounds* bounds; } HwutVhpi_String;

const char* HwutVhpi_text(int slot, const HwutVhpi_String* s);
/* RETURN: the characters of 's', NUL-terminated, in argument slot 'slot'
 *         (0..7) -- valid until the slot is used again.                    */
void        HwutVhpi_result_text(const char* text);
/* RETURN: nothing; 'text' (NULL: the empty text) is the result VHDL fetches. */
int         HwutVhpi_handle_new(void* object, int kind);
/* RETURN: a handle > 0 for 'object'; 0 where the table is full. 'kind' is
 *         the caller's number for what the object is, below 100 in
 *         'hwut_vhpi.c'.                                                   */
void*       HwutVhpi_object(int h, int kind);
/* RETURN: the object of handle 'h' if it is one of 'kind'; NULL, else.     */
void        HwutVhpi_handle_free(int h);
/* RETURN: nothing; handle 'h' names no object.                             */
void        HwutVhpi_handles_free(int kind);
/* RETURN: nothing; no handle names an object of 'kind' any more.          */

#endif
