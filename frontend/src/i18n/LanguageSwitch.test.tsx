import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useTranslation } from 'react-i18next';
import { changeLanguage, i18n } from '.';
import { LanguageSwitch } from './LanguageSwitch';

function Title() {
  const { t } = useTranslation();
  return <h1>{t('home.title')}</h1>;
}

describe('LanguageSwitch', () => {
  beforeEach(async () => {
    await changeLanguage('en');
  });

  it('switches visible text to Hindi and back, and remembers the choice', async () => {
    const user = userEvent.setup();
    render(
      <>
        <LanguageSwitch />
        <Title />
      </>,
    );
    expect(screen.getByRole('heading')).toHaveTextContent('Welcome to AnnaSetu');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Language' }), 'hi');
    expect(await screen.findByRole('heading')).toHaveTextContent('अन्नसेतु में आपका स्वागत है');
    expect(document.documentElement.lang).toBe('hi');
    expect(localStorage.getItem('annasetu.language')).toBe('hi');
    expect(i18n.resolvedLanguage).toBe('hi');

    await user.selectOptions(screen.getByRole('combobox', { name: 'भाषा' }), 'en');
    expect(await screen.findByRole('heading')).toHaveTextContent('Welcome to AnnaSetu');
  });
});
