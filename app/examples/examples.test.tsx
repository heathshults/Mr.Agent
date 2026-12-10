import { render } from '@testing-library/react';
import React from 'react';
import examples, { examplesProps } from './examples';

describe('examples', () => {
    const defaultProps: examplesProps = {};

    it('should render', () => {
        const props = { ...defaultProps };
        const { asFragment, queryByText } = render(<examples {...props} />);

        expect(asFragment()).toMatchSnapshot();
        expect(queryByText('examples')).toBeTruthy();
    });
});
