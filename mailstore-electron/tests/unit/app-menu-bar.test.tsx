// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { AppMenuBar } from '../../src/renderer/components/AppMenuBar';

function renderBar(overrides: Partial<React.ComponentProps<typeof AppMenuBar>> = {}) {
  const props = {
    printEnabled: false,
    onPrint: vi.fn(),
    onQuit: vi.fn(),
    onNavigate: vi.fn(),
    onToggleTheme: vi.fn(),
    ...overrides,
  };
  const utils = render(<AppMenuBar {...props} />);
  return { ...utils, props };
}

describe('AppMenuBar', () => {
  it('renders File and Aiuto top-level items with no dropdowns visible', () => {
    renderBar();
    expect(screen.getByRole('menuitem', { name: /^File$/ })).toBeTruthy();
    expect(screen.getByRole('menuitem', { name: /^Aiuto$/ })).toBeTruthy();
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('opens the File dropdown on click and closes it on a second click', () => {
    renderBar();
    const file = screen.getByRole('menuitem', { name: /^File$/ });
    fireEvent.click(file);
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.click(file);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('closes the open dropdown when clicking outside', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('closes the open dropdown when pressing Escape', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('renders Stampa as aria-disabled when printEnabled is false and does not call onPrint', () => {
    const { props } = renderBar({ printEnabled: false });
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    const stampa = screen.getByRole('menuitem', { name: /Stampa/ });
    expect(stampa.getAttribute('aria-disabled')).toBe('true');
    fireEvent.click(stampa);
    expect(props.onPrint).not.toHaveBeenCalled();
  });

  it('calls onPrint and closes the dropdown when Stampa is clicked and enabled', () => {
    const { props } = renderBar({ printEnabled: true });
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Stampa/ }));
    expect(props.onPrint).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
  });

  it('calls onQuit when Esci is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Esci/ }));
    expect(props.onQuit).toHaveBeenCalledTimes(1);
  });

  it('calls onNavigate("/guida") when Guida utente is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Guida utente/ }));
    expect(props.onNavigate).toHaveBeenCalledWith('/guida');
  });

  it('calls onNavigate("/about") when Informazioni is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Informazioni/ }));
    expect(props.onNavigate).toHaveBeenCalledWith('/about');
  });

  it('calls onToggleTheme when Cambia tema is clicked', () => {
    const { props } = renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Cambia tema/ }));
    expect(props.onToggleTheme).toHaveBeenCalledTimes(1);
  });

  it('switches dropdowns when opening Aiuto while File is open', () => {
    renderBar();
    fireEvent.click(screen.getByRole('menuitem', { name: /^File$/ }));
    expect(screen.getByRole('menu', { name: /File/ })).toBeTruthy();
    fireEvent.click(screen.getByRole('menuitem', { name: /^Aiuto$/ }));
    expect(screen.queryByRole('menu', { name: /File/ })).toBeNull();
    expect(screen.getByRole('menu', { name: /Aiuto/ })).toBeTruthy();
  });
});
