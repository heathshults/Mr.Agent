import { render } from '@testing-library/react';
import React from 'react';
import base-layout, { base-layoutProps } from './base-layout';

describe('base-layout', () => {
    const defaultProps: base-layoutProps = {};

    it('should render', () => {
        const props = { ...defaultProps };
        const { asFragment, queryByText } = render(<base-layout {...props} />);

        expect(asFragment()).toMatchSnapshot();
        expect(queryByText('base-layout')).toBeTruthy();
    });
});
